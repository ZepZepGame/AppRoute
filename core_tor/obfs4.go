// obfs4.go: obfs4 bridges, using Yawning Angel's obfs4 library (see vendor/).
// The normal Tor link runs inside the obfs4 stream. Bridge lines hold secrets: never log them.
package main

import (
	"encoding/hex"
	"errors"
	"net"
	"strings"
	"time"

	"gitlab.com/yawning/obfs4.git/transports/base"
	"gitlab.com/yawning/obfs4.git/transports/obfs4"
	pt "gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/goptlib"
)

type obfs4Bridge struct {
	addr    string
	factory base.ClientFactory
	args    any
}

// parseObfs4 reads the fields "obfs4 ip:port FINGERPRINT cert=... iat-mode=0|1|2".
func parseObfs4(f []string) (*Relay, error) {
	if len(f) < 4 {
		return nil, errors.New("not an obfs4 bridge line")
	}
	if _, _, err := net.SplitHostPort(f[1]); err != nil {
		return nil, errors.New("bridge line: bad address")
	}
	id, err := hex.DecodeString(f[2])
	if err != nil || len(id) != 20 {
		return nil, errors.New("bridge line: bad fingerprint")
	}
	args := pt.Args{}
	for _, a := range f[3:] {
		if k, v, ok := strings.Cut(a, "="); ok {
			args.Add(k, v)
		}
	}
	factory, err := (&obfs4.Transport{}).ClientFactory("")
	if err != nil {
		return nil, errors.New("obfs4 is not available")
	}
	parsed, err := factory.ParseArgs(&args)
	if err != nil {
		return nil, errors.New("bridge line: bad cert= or iat-mode=")
	}
	return &Relay{Addr: f[1], ID: id, Obfs: &obfs4Bridge{f[1], factory, parsed}}, nil
}

// open returns the byte stream to the bridge. Errors never carry the line.
func (o *obfs4Bridge) open() (net.Conn, error) {
	connected := false
	dial := func(_, addr string) (net.Conn, error) {
		c, err := dialOut(addr)
		if err == nil {
			connected = true
			c.SetDeadline(time.Now().Add(30 * time.Second))
		}
		return c, err
	}
	c, err := o.factory.Dial("tcp", o.addr, dial, o.args)
	if err != nil {
		if !connected {
			return nil, errors.New("bridge: cannot connect")
		}
		return nil, errors.New("bridge: obfs4 handshake failed")
	}
	return c, nil
}
