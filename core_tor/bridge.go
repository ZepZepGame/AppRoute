// bridge.go: WebTunnel bridges. TLS to an ordinary web site, an HTTP upgrade request,
// then the normal Tor link runs inside that stream. Bridge lines hold secrets: never log them.
package main

import (
	"bufio"
	"crypto/tls"
	"crypto/x509"
	"encoding/hex"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

type webTunnel struct {
	url  *url.URL
	sni  string // name in the TLS hello and in the certificate check
	dial string // host:port to connect to
}

var webRoots *x509.CertPool // nil = system roots (set only by the tests)

// parseBridge reads "[Bridge] webtunnel addr:port FINGERPRINT url=https://... [servername=x] [addr=ip:port] [ver=x]".
func parseBridge(line string) (*Relay, error) {
	f := strings.Fields(line)
	if len(f) > 0 && strings.EqualFold(f[0], "bridge") {
		f = f[1:]
	}
	if len(f) > 0 && f[0] == "obfs4" {
		return parseObfs4(f)
	}
	if len(f) < 4 || f[0] != "webtunnel" {
		return nil, errors.New("not a webtunnel bridge line")
	}
	if _, _, err := net.SplitHostPort(f[1]); err != nil {
		return nil, errors.New("bridge line: bad address")
	}
	id, err := hex.DecodeString(f[2])
	if err != nil || len(id) != 20 {
		return nil, errors.New("bridge line: bad fingerprint")
	}
	args := map[string]string{}
	for _, a := range f[3:] {
		if k, v, ok := strings.Cut(a, "="); ok {
			args[k] = v
		}
	}
	u, err := url.Parse(args["url"])
	if err != nil || u.Scheme != "https" || u.Hostname() == "" {
		return nil, errors.New("bridge line: url=https://... is required")
	}
	w := &webTunnel{url: u, sni: u.Hostname()}
	if s := args["servername"]; s != "" {
		w.sni = s
	}
	port := u.Port()
	if port == "" {
		port = "443"
	}
	w.dial = net.JoinHostPort(u.Hostname(), port)
	if a := args["addr"]; a != "" {
		if _, _, err := net.SplitHostPort(a); err != nil {
			return nil, errors.New("bridge line: bad addr=")
		}
		w.dial = a
	}
	return &Relay{Addr: f[1], ID: id, Web: w}, nil
}

// parseBridges reads one bridge per line (webtunnel and obfs4 may be mixed); empty lines and
// # comments are skipped. A bad line is left out; it is an error only when no line is usable.
func parseBridges(text string) (out []*Relay, err error) {
	var bad []string
	for n, line := range strings.Split(text, "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		r, e := parseBridge(line)
		if e != nil {
			bad, err = append(bad, strconv.Itoa(n+1)), e
			continue
		}
		out = append(out, r)
	}
	if len(out) == 0 {
		return nil, err
	}
	if len(bad) > 0 {
		log.Printf("bridge line(s) %s skipped", strings.Join(bad, ", "))
	}
	return out, nil
}

type bufConn struct {
	net.Conn
	br *bufio.Reader
}

func (c bufConn) Read(p []byte) (int, error) { return c.br.Read(p) }

// open returns the byte stream to the bridge. Errors never carry the url.
func (w *webTunnel) open() (net.Conn, error) {
	raw, err := dialOut(w.dial)
	if err != nil {
		return nil, errors.New("bridge: cannot connect")
	}
	raw.SetDeadline(time.Now().Add(25 * time.Second))
	fail := func(msg string) (net.Conn, error) { raw.Close(); return nil, errors.New("bridge: " + msg) }
	c := tls.Client(raw, &tls.Config{ServerName: w.sni, RootCAs: webRoots, MinVersion: tls.VersionTLS12,
		NextProtos: []string{"http/1.1"}})
	if err := c.Handshake(); err != nil {
		return fail("TLS failed (" + tlsReason(err) + ")")
	}
	if _, err := fmt.Fprintf(c, "GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: Go-http-client/1.1\r\n"+
		"Connection: Upgrade\r\nUpgrade: websocket\r\n\r\n", w.url.RequestURI(), w.url.Host); err != nil {
		return fail("request failed")
	}
	br := bufio.NewReader(c)
	res, err := http.ReadResponse(br, &http.Request{Method: http.MethodGet})
	if err != nil {
		return fail("no answer")
	}
	if res.StatusCode != http.StatusSwitchingProtocols {
		return fail(fmt.Sprintf("server answered %d instead of 101", res.StatusCode))
	}
	return bufConn{c, br}, nil // the caller sets its own deadline
}

func tlsReason(err error) string {
	var v *tls.CertificateVerificationError
	if errors.As(err, &v) {
		return "certificate not accepted"
	}
	return "handshake"
}
