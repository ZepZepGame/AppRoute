// dir.go: consensus + microdescriptors (signature checked), path selection, circuit pool.
package main

import (
	"bytes"
	"compress/zlib"
	"crypto"
	"crypto/rsa"
	"crypto/sha1"
	"crypto/sha256"
	"crypto/x509"
	"encoding/base64"
	"encoding/hex"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"log"
	"math/rand/v2"
	"net"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"
)

type Node struct {
	Relay
	flags   map[string]bool
	bw      int
	micro   string // base64 sha256 of the microdescriptor
	accept  bool
	ports   [][2]int
	family  []string
	country string
	loaded  bool
}

type Dir struct {
	mu          sync.Mutex
	nodes       []*Node
	weights     map[string]int
	validUntil  time.Time
	authorities []*Relay
	trusted     map[string]bool // v3 identity fingerprints
	fallbacks   []*Relay
	data        string
	testnet     bool
	geo         *GeoIP
	gfail       int
	lastDir     *Relay   // last directory server that answered; tried first (guarded by mu)
	bridges     []*Relay // when set, every connection to the Tor network goes through one of them
}

// dirGet sends one HTTP request over a directory stream of a one-hop circuit.
func dirGet(c *Circuit, path string) ([]byte, error) {
	s, err := c.Open("")
	if err != nil {
		return nil, err
	}
	defer s.Close()
	timer := time.AfterFunc(90*time.Second, func() { c.fail(errors.New("directory request timed out")) })
	defer timer.Stop()
	if _, err := fmt.Fprintf(s, "GET %s HTTP/1.0\r\nAccept-Encoding: deflate\r\n\r\n", path); err != nil {
		return nil, err
	}
	raw, err := io.ReadAll(io.LimitReader(s, 40<<20))
	if err != nil {
		return nil, err
	}
	head, body, ok := bytes.Cut(raw, []byte("\r\n\r\n"))
	if !ok || !bytes.HasPrefix(head, []byte("HTTP/1.")) || !bytes.Contains(head[:min(20, len(head))], []byte(" 200")) {
		return nil, fmt.Errorf("directory answered with an error for %s", path[:min(40, len(path))])
	}
	if bytes.Contains(bytes.ToLower(head), []byte("content-encoding: deflate")) {
		z, err := zlib.NewReader(bytes.NewReader(body))
		if err != nil {
			return nil, err
		}
		return io.ReadAll(io.LimitReader(z, 60<<20))
	}
	return body, nil
}

func pemAfter(text, key string) []byte {
	i := strings.Index(text, "\n"+key+"\n")
	if i < 0 {
		return nil
	}
	b, _ := pem.Decode([]byte(text[i+len(key)+2:]))
	if b == nil {
		return nil
	}
	return b.Bytes
}

// signingKeys returns digest(signing key) -> key for certificates issued by trusted authorities.
func (d *Dir) signingKeys(text string) map[string]*rsa.PublicKey {
	out := map[string]*rsa.PublicKey{}
	for _, part := range strings.Split(text, "dir-key-certificate-version ")[1:] {
		cert := "dir-key-certificate-version " + part
		id, err1 := x509.ParsePKCS1PublicKey(pemAfter(cert, "dir-identity-key"))
		sk, err2 := x509.ParsePKCS1PublicKey(pemAfter(cert, "dir-signing-key"))
		end := strings.Index(cert, "\ndir-key-certification\n")
		if err1 != nil || err2 != nil || end < 0 {
			continue
		}
		fp := sha1.Sum(x509.MarshalPKCS1PublicKey(id))
		if !d.trusted[strings.ToUpper(hex.EncodeToString(fp[:]))] {
			continue
		}
		digest := sha1.Sum([]byte(cert[:end+len("\ndir-key-certification\n")]))
		if rsa.VerifyPKCS1v15(id, crypto.Hash(0), digest[:], pemAfter(cert, "dir-key-certification")) != nil {
			continue
		}
		if i := strings.Index(cert, "\ndir-key-expires "); i >= 0 {
			t, err := time.Parse("2006-01-02 15:04:05", cert[i+17:min(i+36, len(cert))])
			if err != nil || time.Now().After(t) {
				continue
			}
		}
		sd := sha1.Sum(x509.MarshalPKCS1PublicKey(sk))
		out[fmt.Sprintf("%X %X", fp[:], sd[:])] = sk
	}
	return out
}

// verify requires signatures of more than half of the trusted authorities.
func (d *Dir) verify(consensus, certs string) error {
	keys := d.signingKeys(certs)
	start := strings.Index(consensus, "network-status-version")
	first := strings.Index(consensus, "\ndirectory-signature ")
	if start < 0 || first < 0 {
		return errors.New("not a consensus")
	}
	signed := sha256.Sum256([]byte(consensus[start : first+len("\ndirectory-signature ")]))
	good := map[string]bool{}
	for _, part := range strings.Split(consensus[first:], "\ndirectory-signature ")[1:] {
		line, rest, _ := strings.Cut(part, "\n")
		f := strings.Fields(line)
		if len(f) != 3 || f[0] != "sha256" {
			continue
		}
		b, _ := pem.Decode([]byte(rest))
		k := keys[f[1]+" "+f[2]]
		if b != nil && k != nil && rsa.VerifyPKCS1v15(k, crypto.Hash(0), signed[:], b.Bytes) == nil {
			good[f[1]] = true
		}
	}
	if len(good) <= len(d.trusted)/2 {
		return fmt.Errorf("consensus has %d valid signatures of %d authorities", len(good), len(d.trusted))
	}
	return nil
}

func (d *Dir) parse(text string) error {
	var nodes []*Node
	var n *Node
	weights := map[string]int{}
	var valid time.Time
	for _, line := range strings.Split(text, "\n") {
		f := strings.Fields(line)
		if len(f) < 2 {
			continue
		}
		switch f[0] {
		case "valid-until":
			valid, _ = time.Parse("2006-01-02 15:04:05", strings.Join(f[1:], " "))
		case "r": // r nick identity date time ip orport dirport
			n = nil
			if len(f) < 8 {
				continue
			}
			id, err := base64.RawStdEncoding.DecodeString(f[2])
			if err != nil || len(id) != 20 || net.ParseIP(f[5]).To4() == nil {
				continue
			}
			n = &Node{Relay: Relay{Addr: net.JoinHostPort(f[5], f[6]), ID: id}, flags: map[string]bool{}}
			nodes = append(nodes, n)
		case "m":
			if n != nil {
				n.micro = f[1]
			}
		case "s":
			if n != nil {
				for _, x := range f[1:] {
					n.flags[x] = true
				}
			}
		case "w":
			if n != nil {
				n.bw, _ = strconv.Atoi(strings.TrimPrefix(f[1], "Bandwidth="))
			}
		case "bandwidth-weights":
			for _, x := range f[1:] {
				k, v, _ := strings.Cut(x, "=")
				weights[k], _ = strconv.Atoi(v)
			}
		}
	}
	if time.Now().After(valid) {
		return errors.New("consensus expired (check the system clock)")
	}
	if len(nodes) < 3 {
		return errors.New("consensus lists too few relays")
	}
	d.nodes, d.weights, d.validUntil = nodes, weights, valid
	return nil
}

func (d *Dir) oneHop() (*Circuit, error) {
	list := append(slices.Clone(d.fallbacks), d.authorities...)
	if len(d.bridges) > 0 { // never touch a public relay directly
		list = slices.Clone(d.bridges)
	}
	rand.Shuffle(len(list), func(i, j int) { list[i], list[j] = list[j], list[i] })
	if d.lastDir != nil {
		list = append([]*Relay{d.lastDir}, list...)
	}
	var last error = errors.New("no directory servers configured")
	for _, r := range list[:min(6, len(list))] {
		c, err := NewCircuit([]*Relay{r})
		if err == nil {
			d.lastDir = r
			return c, nil
		}
		d.lastDir = nil
		last = err
	}
	return nil, fmt.Errorf("cannot reach any directory server: %w", last)
}

// Refresh loads the consensus from the disk cache or downloads and verifies a new one.
func (d *Dir) Refresh() error {
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.nodes != nil && time.Until(d.validUntil) > 30*time.Minute {
		return nil
	}
	cf, kf := filepath.Join(d.data, "consensus"), filepath.Join(d.data, "certs")
	if cons, e1 := os.ReadFile(cf); e1 == nil && d.nodes == nil {
		if certs, e2 := os.ReadFile(kf); e2 == nil && d.verify(string(cons), string(certs)) == nil && d.parse(string(cons)) == nil {
			return nil
		}
	}
	err := d.download(cf, kf)
	if err != nil && d.nodes != nil && time.Now().Before(d.validUntil) {
		return nil // keep using the list we have while it is still valid
	}
	return err
}

func (d *Dir) download(cf, kf string) error {
	c, err := d.oneHop()
	if err != nil {
		return err
	}
	defer c.fail(errors.New("done"))
	log.Print("downloading relay list...")
	cons, err := dirGet(c, "/tor/status-vote/current/consensus-microdesc")
	if err != nil {
		d.lastDir = nil
		return err
	}
	certs, err := dirGet(c, "/tor/keys/all")
	if err != nil {
		d.lastDir = nil
		return err
	}
	if err := d.verify(string(cons), string(certs)); err != nil {
		return err
	}
	if err := d.parse(string(cons)); err != nil {
		return err
	}
	os.WriteFile(cf, cons, 0o600)
	os.WriteFile(kf, certs, 0o600)
	log.Printf("relay list verified: %d relays", len(d.nodes))
	return nil
}

func parseMicro(n *Node, md string) {
	for _, line := range strings.Split(md, "\n") {
		f := strings.Fields(line)
		if len(f) < 2 {
			continue
		}
		switch f[0] {
		case "ntor-onion-key":
			n.Ntor, _ = base64.RawStdEncoding.DecodeString(strings.TrimRight(f[1], "="))
		case "id":
			if f[1] == "ed25519" && len(f) > 2 {
				n.Ed, _ = base64.RawStdEncoding.DecodeString(f[2])
			}
		case "family":
			n.family = f[1:]
		case "p":
			if len(f) == 3 {
				n.accept = f[1] == "accept"
				for _, r := range strings.Split(f[2], ",") {
					a, b, ok := strings.Cut(r, "-")
					if !ok {
						b = a
					}
					x, _ := strconv.Atoi(a)
					y, _ := strconv.Atoi(b)
					n.ports = append(n.ports, [2]int{x, y})
				}
			}
		}
	}
}

// load fetches the microdescriptors of the given nodes (verified by their digest).
func (d *Dir) load(nodes []*Node) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	want := map[string]*Node{}
	var keys []string
	for _, n := range nodes {
		if !n.loaded {
			want[n.micro] = n
			keys = append(keys, n.micro)
		}
	}
	if len(keys) == 0 {
		return nil
	}
	c, err := d.oneHop()
	if err != nil {
		return err
	}
	defer c.fail(errors.New("done"))
	body, err := dirGet(c, "/tor/micro/d/"+strings.Join(keys, "-"))
	if err != nil {
		d.lastDir = nil
		return err
	}
	text := string(body)
	for text != "" {
		end := strings.Index(text[1:], "\nonion-key")
		md := text
		if end >= 0 {
			md, text = text[:end+2], text[end+2:]
		} else {
			text = ""
		}
		sum := sha256.Sum256([]byte(md))
		if n := want[base64.RawStdEncoding.EncodeToString(sum[:])]; n != nil {
			parseMicro(n, md)
			n.loaded = len(n.Ntor) == 32
		}
	}
	return nil
}

func (n *Node) allows(port int) bool {
	if n.ports == nil {
		return false
	}
	for _, r := range n.ports {
		if port >= r[0] && port <= r[1] {
			return n.accept
		}
	}
	return !n.accept
}

// pick chooses a relay at random, weighted by bandwidth and position.
func (d *Dir) pick(pos string, ok func(*Node) bool) *Node {
	var list []*Node
	var sum []int
	total := 0
	for _, n := range d.nodes {
		if !n.flags["Running"] || !n.flags["Valid"] || !n.flags["Fast"] && !d.testnet || !ok(n) {
			continue
		}
		g, e := n.flags["Guard"], n.flags["Exit"] && !n.flags["BadExit"]
		suffix := "m"
		switch {
		case g && e:
			suffix = "d"
		case g:
			suffix = "g"
		case e:
			suffix = "e"
		}
		w, found := d.weights["W"+pos+suffix]
		if !found {
			w = 10000
		}
		if pos == "m" && suffix == "m" {
			w = 10000
		}
		v := n.bw*w/10000 + 1
		total += v
		list, sum = append(list, n), append(sum, total)
	}
	if total == 0 {
		return nil
	}
	i, _ := slices.BinarySearch(sum, rand.IntN(total)+1)
	return list[i]
}

func (d *Dir) clash(a, b *Node) bool {
	if a == b || bytes.Equal(a.ID, b.ID) {
		return true
	}
	if d.testnet || a.Web != nil || b.Web != nil || a.Obfs != nil || b.Obfs != nil {
		return false
	}
	x, y := strings.SplitN(a.Addr, ".", 3), strings.SplitN(b.Addr, ".", 3)
	if x[0] == y[0] && x[1] == y[1] { // same /16
		return true
	}
	has := func(n, m *Node) bool {
		return slices.Contains(n.family, "$"+strings.ToUpper(hex.EncodeToString(m.ID)))
	}
	return has(a, b) && has(b, a)
}

// guard keeps the same entry relay between runs (stored in the data folder).
func (d *Dir) guard(avoid *Node) (*Node, error) {
	gf := filepath.Join(d.data, "guard")
	saved, _ := os.ReadFile(gf)
	keep := false // the saved guard is fine but clashes with this exit: do not replace it
	for _, n := range d.nodes {
		if hex.EncodeToString(n.ID) == string(saved) && n.flags["Running"] {
			if !d.clash(n, avoid) {
				return n, nil
			}
			keep = true
		}
	}
	n := d.pick("g", func(n *Node) bool {
		return (d.testnet || n.flags["Guard"] && n.flags["Stable"]) && !d.clash(n, avoid)
	})
	if n == nil {
		return nil, errors.New("no usable guard relay")
	}
	if !keep {
		os.WriteFile(gf, []byte(hex.EncodeToString(n.ID)), 0o600)
	}
	return n, nil
}

// bridgeNode is the entry hop when bridges are used (no ntor key: CREATE_FAST inside the TLS link).
func (d *Dir) bridgeNode() *Node {
	d.mu.Lock()
	defer d.mu.Unlock()
	r := d.lastDir
	if r == nil {
		r = d.bridges[rand.IntN(len(d.bridges))]
	}
	return &Node{Relay: *r, loaded: true}
}

// Build makes a 3-hop circuit whose exit allows port (and is in country, when set).
func (d *Dir) Build(port int, country string) (*Circuit, *Node, error) {
	if err := d.Refresh(); err != nil {
		return nil, nil, err
	}
	// exit policies live in microdescriptors: load a weighted sample of exits first
	seen := map[*Node]bool{}
	var sample []*Node
	for i := 0; i < 300 && len(sample) < 24; i++ {
		e := d.pick("e", func(n *Node) bool {
			return n.flags["Exit"] && !n.flags["BadExit"] && (country == "" || d.geo.Country(n.Addr) == country)
		})
		if e == nil {
			break
		}
		if !seen[e] {
			seen[e] = true
			sample = append(sample, e)
		}
	}
	if err := d.load(sample); err != nil {
		return nil, nil, err
	}
	var exit *Node
	for _, e := range sample { // sample order is already bandwidth weighted
		if e.loaded && e.allows(port) {
			exit = e
			break
		}
	}
	if exit == nil {
		return nil, nil, fmt.Errorf("no exit relay for port %d %s", port, country)
	}
	var guard *Node
	var err error
	if len(d.bridges) > 0 {
		guard = d.bridgeNode()
	} else if guard, err = d.guard(exit); err != nil {
		return nil, nil, err
	}
	mid := d.pick("m", func(n *Node) bool { return !d.clash(n, exit) && !d.clash(n, guard) })
	if mid == nil {
		return nil, nil, errors.New("no usable middle relay")
	}
	if err := d.load([]*Node{guard, mid}); err != nil {
		return nil, nil, err
	}
	if !guard.loaded || !mid.loaded {
		return nil, nil, errors.New("missing relay keys")
	}
	c, err := NewCircuit([]*Relay{&guard.Relay, &mid.Relay, &exit.Relay})
	if err != nil && len(d.bridges) > 0 {
		d.mu.Lock()
		d.lastDir = nil // try another bridge next time
		d.mu.Unlock()
	} else if err != nil {
		if d.gfail++; d.gfail >= 4 { // the saved guard may be unreachable: choose another one next time
			os.Remove(filepath.Join(d.data, "guard"))
			d.gfail = 0
		}
	} else {
		d.gfail = 0
	}
	return c, exit, err
}

// ---------- circuit pool ----------

func (c *Circuit) idle() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return len(c.streams) == 0
}

type pooled struct {
	c    *Circuit
	exit *Node
	born time.Time
}

type Pool struct {
	mu      sync.Mutex
	d       *Dir
	country string
	list    []*pooled
}

// Dial opens a stream to host:port, reusing a young circuit and building a new one when needed.
func (p *Pool) Dial(host string, port int) (*Stream, error) {
	target := net.JoinHostPort(host, strconv.Itoa(port))
	var last error
	for attempt := 0; attempt < 3; attempt++ {
		c, err := p.circuit(port, attempt > 0)
		if err != nil {
			last = err
			continue
		}
		s, err := c.Open(target)
		if err == nil {
			return s, nil
		}
		last = err
	}
	return nil, last
}

func (p *Pool) circuit(port int, fresh bool) (*Circuit, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	for _, x := range p.list { // close old circuits that carry no streams
		if time.Since(x.born) >= 10*time.Minute && x.c.idle() {
			x.c.fail(errors.New("retired"))
		}
	}
	p.list = slices.DeleteFunc(p.list, func(x *pooled) bool { return !x.c.Alive() })
	if !fresh {
		for i := len(p.list) - 1; i >= 0; i-- {
			if x := p.list[i]; time.Since(x.born) < 10*time.Minute && x.exit.allows(port) {
				return x.c, nil
			}
		}
	}
	c, exit, err := p.d.Build(port, p.country)
	if err != nil {
		return nil, err
	}
	log.Printf("circuit ready (exit %s)", p.d.geo.Country(exit.Addr))
	p.list = append(p.list, &pooled{c, exit, time.Now()})
	return c, nil
}
