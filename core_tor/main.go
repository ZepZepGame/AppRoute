// sm-tor: a small Tor client that offers a local HTTP CONNECT proxy.
// It is for getting through filtering; it does NOT give the anonymity of the official Tor.
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"slices"
	"strconv"
	"strings"
	"time"
)

// Directory authorities and a few fallback relays, from the list built into official Tor.
var authorities = []string{ // orport-address identity v3identity
	"128.31.0.39:9201 1A25C6358DB91342AA51720A5038B72742732498 F533C81CEF0BC0267857C99B2F471ADF249FA232",
	"217.196.147.77:443 FAA4BCA4A6AC0FB4CA2F8AD5A11D9E122BA894F6 2F3DF9CA0E5D36F2685A2DA67184EB8DCB8CBA8C",
	"45.66.35.11:443 7EA6EAD6FD83083C538F44038BBFA077587DD755 E8A9C45EDE6D711294FADF8E7951F4DE6CA56B58",
	"131.188.40.189:443 F2044413DAC2E02E3D6BCF4735A19BCA1DE97281 ED03BB616EB2F60BEC80151114BB25CEF515B226",
	"193.23.244.244:443 7BE683E65D48141321C5ED92F075C55364AC7123 0232AF901C31A04EE9848595AF9BB7620D4C5B2E",
	"171.25.193.9:80 BD6A829255CB08E66FBE7D3748363586E46B3810 49015F787433103580E3B66A1707A00E60F2D15B",
	"199.58.81.140:443 74A910646BCEEFBCD2E874FC1DC997430F968145 23D15D965BC35114467363C165C4F724B64B4F66",
	"204.13.164.118:443 24E2F139121D4394C54B5BCC368B3B411857C413 27102BC123E7AF1D4741AE047E160C91ADC76B21",
	"216.218.219.41:443 E3E42D35F801C9D5AB23584E0025D56FE2B33396 70849B868D606BAECFB6128C5E3D782029AA394F",
}

const fallbackList = "64.65.62.122:443=4F067C5C488173987B568CD7245F1CA71DEE996B 192.76.153.253:9005=6DAD7AF818F4E1CDA7909DF2E4018A998BE21113 " +
	"64.65.1.6:443=61FDC20A73FD35D96C3BE5EE984156210B10A491 45.83.104.137:9600=CFF9C18036D401579C473177C0D95B463AD371F7 " +
	"102.211.56.112:80=EB0EEE7C95D2B4324115C07FE175CB1D1DF18B99 193.108.117.103:9001=438F3EA4C9FB0DB63F5377A3271AB5435FAD7E04 " +
	"91.158.13.188:9001=49B1EF7777C56048D30D3DD756BE1EEDFFDF470C 209.58.180.236:9001=0371E4EC901C4FC77FEA2AA5BE4218F0BE1F6CE3 " +
	"64.65.62.119:443=5983A781B6525C7918CFD9ABAB035BBA16105B32 64.95.10.169:19001=579795881A9BEB88E42FDDA8E5A45EE7606CFC01 " +
	"65.21.94.13:9001=509EAB4C5D10C9A9A24B4EA0CE402C047A2D64E6 64.65.1.49:443=7E338F23CC660D83C0150087473767DAD0FB0556 " +
	"185.181.60.39:9001=FF39B0037CAF4E9A014DB1CC0E4FDEC19B1E6B3A 176.125.242.131:443=EABB390323F80D4457BAA5CEEE511455700E929D"

var upstream *url.URL

// dialOut connects to a relay, directly or through a local http:// or socks5:// proxy.
func dialOut(addr string) (net.Conn, error) {
	if upstream == nil {
		return net.DialTimeout("tcp", addr, 15*time.Second)
	}
	c, err := net.DialTimeout("tcp", upstream.Host, 10*time.Second)
	if err != nil {
		return nil, err
	}
	c.SetDeadline(time.Now().Add(20 * time.Second))
	if upstream.Scheme == "socks5" {
		err = socksConnect(c, addr)
	} else {
		err = httpConnect(c, addr)
	}
	if err != nil {
		c.Close()
		return nil, err
	}
	c.SetDeadline(time.Time{})
	return c, nil
}

func socksConnect(c net.Conn, addr string) error {
	host, ps, _ := net.SplitHostPort(addr)
	port, _ := strconv.Atoi(ps)
	if _, err := c.Write([]byte{5, 1, 0}); err != nil {
		return err
	}
	b := make([]byte, 262)
	if _, err := io.ReadFull(c, b[:2]); err != nil || b[1] != 0 {
		return errors.New("upstream SOCKS refused")
	}
	req := []byte{5, 1, 0}
	if ip := net.ParseIP(host); ip == nil { // a name (bridge url): the proxy resolves it
		req = append(append(req, 3, byte(len(host))), host...)
	} else if v4 := ip.To4(); v4 != nil {
		req = append(append(req, 1), v4...)
	} else {
		req = append(append(req, 4), ip...)
	}
	if _, err := c.Write(binary.BigEndian.AppendUint16(req, uint16(port))); err != nil {
		return err
	}
	if _, err := io.ReadFull(c, b[:5]); err != nil || b[1] != 0 {
		return errors.New("upstream SOCKS cannot connect")
	}
	rest := map[byte]int{1: 5, 4: 17, 3: int(b[4]) + 2}[b[3]]
	_, err := io.ReadFull(c, b[:rest])
	return err
}

func httpConnect(c net.Conn, addr string) error {
	if _, err := fmt.Fprintf(c, "CONNECT %s HTTP/1.1\r\nHost: %s\r\n\r\n", addr, addr); err != nil {
		return err
	}
	var head []byte
	one := make([]byte, 1) // byte by byte: nothing after the header may be swallowed
	for !strings.HasSuffix(string(head), "\r\n\r\n") {
		if _, err := c.Read(one); err != nil || len(head) > 8192 {
			return errors.New("upstream proxy closed the connection")
		}
		head = append(head, one[0])
	}
	f := strings.Fields(string(head))
	if len(f) < 2 || f[1] != "200" {
		return errors.New("upstream proxy refused CONNECT")
	}
	return nil
}

func relayOf(addr, fp string) *Relay {
	id, err := hex.DecodeString(fp)
	if err != nil || len(id) != 20 {
		log.Fatal("bad relay fingerprint")
	}
	return &Relay{Addr: addr, ID: id}
}

func newDir(data, testnet string) *Dir {
	d := &Dir{data: data, trusted: map[string]bool{}}
	auths, falls := authorities, strings.Fields(fallbackList)
	if testnet != "" { // private test network: "addr identity v3identity" per line
		b, err := os.ReadFile(testnet)
		if err != nil {
			log.Fatal(err)
		}
		auths, falls, d.testnet = strings.Split(strings.TrimSpace(string(b)), "\n"), nil, true
	}
	for _, a := range auths {
		f := strings.Fields(a)
		d.authorities = append(d.authorities, relayOf(f[0], f[1]))
		d.trusted[f[2]] = true
	}
	for _, x := range falls {
		addr, fp, _ := strings.Cut(x, "=")
		d.fallbacks = append(d.fallbacks, relayOf(addr, fp))
	}
	return d
}

// GeoIP reads Tor's geoip file ("start,end,CC" with numeric IPv4).
type GeoIP struct {
	start, end []uint32
	cc         []string
}

func loadGeo(path string) (*GeoIP, error) {
	g := &GeoIP{}
	if path == "" {
		return g, nil
	}
	f, err := os.Open(path)
	if err != nil {
		return g, err
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		p := strings.Split(sc.Text(), ",")
		if len(p) != 3 {
			continue
		}
		a, e1 := strconv.ParseUint(p[0], 10, 32)
		b, e2 := strconv.ParseUint(p[1], 10, 32)
		if e1 == nil && e2 == nil {
			g.start, g.end, g.cc = append(g.start, uint32(a)), append(g.end, uint32(b)), append(g.cc, p[2])
		}
	}
	return g, sc.Err()
}

func (g *GeoIP) Country(addr string) string {
	host, _, _ := net.SplitHostPort(addr)
	ip := net.ParseIP(host).To4()
	if g == nil || ip == nil {
		return "??"
	}
	v := binary.BigEndian.Uint32(ip)
	i, found := slices.BinarySearch(g.start, v)
	if !found {
		i--
	}
	if i >= 0 && v <= g.end[i] {
		return g.cc[i]
	}
	return "??"
}

func serve(c net.Conn, p *Pool) {
	defer c.Close()
	c.SetReadDeadline(time.Now().Add(30 * time.Second))
	br := bufio.NewReader(c)
	req, err := http.ReadRequest(br)
	if err != nil {
		return
	}
	c.SetReadDeadline(time.Time{})
	if req.Method != http.MethodConnect {
		io.WriteString(c, "HTTP/1.1 405 Only CONNECT\r\n\r\n")
		return
	}
	host, ps, err := net.SplitHostPort(req.Host)
	port, e2 := strconv.Atoi(ps)
	if err != nil || e2 != nil || port < 1 || port > 65535 {
		return
	}
	s, err := p.Dial(host, port)
	if err != nil {
		log.Printf("connect failed: %v", err) // never log the destination
		io.WriteString(c, "HTTP/1.1 502 Bad Gateway\r\n\r\n")
		return
	}
	defer s.Close()
	io.WriteString(c, "HTTP/1.1 200 Connection established\r\n\r\n")
	done := make(chan struct{}, 2)
	go func() { io.Copy(s, br); done <- struct{}{} }()
	go func() { io.Copy(c, s); done <- struct{}{} }()
	<-done
}

func main() {
	listen := flag.String("listen", "127.0.0.1:9150", "local HTTP CONNECT proxy (loopback only)")
	up := flag.String("upstream", "", "reach Tor through http://127.0.0.1:port or socks5://127.0.0.1:port")
	data := flag.String("data", "tor_data", "folder for the relay list and the guard")
	country := flag.String("exit", "", "exit country code, for example de (needs -geoip)")
	geo := flag.String("geoip", "", "Tor geoip file")
	testnet := flag.String("testnet", "", "private test network file (development only)")
	flag.Parse()
	log.SetFlags(log.Ltime)
	if *up != "" {
		u, err := url.Parse(*up)
		if err != nil || u.Host == "" || u.Scheme != "http" && u.Scheme != "socks5" {
			log.Fatal("-upstream must be http://host:port or socks5://host:port")
		}
		upstream = u
	}
	host, _, err := net.SplitHostPort(*listen)
	if ip := net.ParseIP(host); err != nil || ip == nil || !ip.IsLoopback() {
		log.Fatal("-listen must be a loopback address")
	}
	if *country != "" && *geo == "" {
		log.Fatal("-exit needs -geoip")
	}
	if err := os.MkdirAll(*data, 0o700); err != nil {
		log.Fatal(err)
	}
	d := newDir(*data, *testnet)
	if d.geo, err = loadGeo(*geo); err != nil {
		log.Fatal(err)
	}
	// bridge lines come from the environment so they are not visible in the process arguments
	if d.bridges, err = parseBridges(os.Getenv("SMTOR_BRIDGES")); err != nil {
		log.Fatal(err)
	}
	if len(d.bridges) > 0 {
		log.Printf("using %d bridge(s)", len(d.bridges))
	}
	pool := &Pool{d: d, country: strings.ToUpper(*country)}
	ln, err := net.Listen("tcp", *listen)
	if err != nil {
		log.Fatal(err)
	}
	log.Printf("proxy on %s", *listen)
	go func() { // warm up
		if _, err := pool.circuit(443, false); err != nil {
			log.Printf("not ready: %v", err)
		}
	}()
	for {
		c, err := ln.Accept()
		if err != nil {
			log.Fatal(err)
		}
		go serve(c, pool)
	}
}
