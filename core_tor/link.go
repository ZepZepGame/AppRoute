// link.go: TLS link, circuits (CREATE_FAST / ntor), relay crypto, streams (tor-spec).
package main

import (
	"bytes"
	"crypto"
	"crypto/aes"
	"crypto/cipher"
	"crypto/ecdh"
	"crypto/ed25519"
	"crypto/hkdf"
	"crypto/hmac"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha1"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding"
	"encoding/binary"
	"errors"
	"fmt"
	"hash"
	"io"
	"net"
	"sync"
	"time"
)

const (
	cellRelay, cellDestroy, cellCreateFast, cellCreatedFast = 3, 4, 5, 6
	cellVersions, cellNetinfo, cellRelayEarly, cellCreate2  = 7, 8, 9, 10
	cellCreated2, cellCerts                                 = 11, 129
	rBegin, rData, rEnd, rConnected, rSendme                = 1, 2, 3, 4, 5
	rTruncated, rBeginDir, rExtend2, rExtended2             = 9, 13, 14, 15
	payloadLen, relayData                                   = 509, 498
)

// Relay is what we need to know about one onion router.
type Relay struct {
	Addr     string       // ip:orport
	ID       []byte       // 20 bytes, SHA1 of the RSA identity key
	Ed, Ntor []byte       // 32 bytes each, from the microdescriptor
	Web      *webTunnel   // set for a WebTunnel bridge: reached through it, not by Addr
	Obfs     *obfs4Bridge // set for an obfs4 bridge
}

type hop struct {
	enc, dec cipher.Stream
	fd, bd   hash.Hash
}

type Circuit struct {
	conn    net.Conn
	id      uint32
	hops    []*hop
	wmu     sync.Mutex // cell order = crypto order
	mu      sync.Mutex
	cond    *sync.Cond
	streams map[uint16]*Stream
	nextID  uint16
	window  int // package window
	recvd   int
	early   int
	ctrl    chan []byte // EXTENDED2
	err     error
	done    chan struct{}
}

// ---------- link ----------

func readCell(r io.Reader) (circ uint32, cmd byte, body []byte, err error) {
	var h [5]byte
	if _, err = io.ReadFull(r, h[:]); err != nil {
		return
	}
	circ, cmd = binary.BigEndian.Uint32(h[:4]), h[4]
	n := payloadLen
	if cmd == cellVersions || cmd >= 128 {
		var l [2]byte
		if _, err = io.ReadFull(r, l[:]); err != nil {
			return
		}
		n = int(binary.BigEndian.Uint16(l[:]))
	}
	body = make([]byte, n)
	_, err = io.ReadFull(r, body)
	return
}

func fixedCell(circ uint32, cmd byte, data []byte) []byte {
	b := make([]byte, 5+payloadLen)
	binary.BigEndian.PutUint32(b, circ)
	b[4] = cmd
	copy(b[5:], data)
	return b
}

func edCert(b []byte, signer []byte) (key, signedWith []byte, err error) {
	if len(b) < 40+64 || b[0] != 1 {
		return nil, nil, errors.New("bad ed25519 cert")
	}
	if time.Now().After(time.Unix(int64(binary.BigEndian.Uint32(b[2:]))*3600, 0)) {
		return nil, nil, errors.New("relay cert expired (check the system clock)")
	}
	key = b[7:39]
	p, end := 40, len(b)-64
	for i := 0; i < int(b[39]) && p+4 <= end; i++ {
		n := int(binary.BigEndian.Uint16(b[p:]))
		if p+4+n > end {
			break
		}
		if b[p+2] == 4 && n == 32 {
			signedWith = b[p+4 : p+36]
		}
		p += 4 + n
	}
	if signer == nil {
		signer = signedWith
	}
	if len(signer) != 32 || !ed25519.Verify(signer, b[:end], b[end:]) {
		return nil, nil, errors.New("bad ed25519 signature")
	}
	return key, signer, nil
}

// checkCerts proves that the TLS peer owns the identity we expect.
func checkCerts(body, tlsDER []byte, want *Relay) error {
	certs := map[byte][]byte{}
	if len(body) < 1 {
		return errors.New("empty CERTS")
	}
	p := 1
	for i := 0; i < int(body[0]); i++ {
		if p+3 > len(body) {
			return errors.New("short CERTS")
		}
		t, n := body[p], int(binary.BigEndian.Uint16(body[p+1:]))
		p += 3
		if p+n > len(body) {
			return errors.New("short CERTS")
		}
		if _, dup := certs[t]; dup {
			return errors.New("duplicate cert")
		}
		certs[t] = body[p : p+n]
		p += n
	}
	signing, identity, err := edCert(certs[4], nil) // identity -> signing key
	if err != nil {
		return err
	}
	linkDigest, _, err := edCert(certs[5], signing) // signing -> TLS cert
	if err != nil {
		return err
	}
	if d := sha256.Sum256(tlsDER); !bytes.Equal(d[:], linkDigest) {
		return errors.New("TLS certificate is not the certified one")
	}
	rsaCert, err := x509.ParseCertificate(certs[2])
	if err != nil {
		return fmt.Errorf("rsa identity cert: %w", err)
	}
	pub, ok := rsaCert.PublicKey.(*rsa.PublicKey)
	if !ok {
		return errors.New("identity key is not RSA")
	}
	x := certs[7] // RSA identity -> ed25519 identity
	if len(x) < 37 || len(x) < 37+int(x[36]) || !bytes.Equal(x[:32], identity) {
		return errors.New("bad cross-certificate")
	}
	if time.Now().After(time.Unix(int64(binary.BigEndian.Uint32(x[32:]))*3600, 0)) {
		return errors.New("cross-certificate expired")
	}
	d := sha256.Sum256(append([]byte("Tor TLS RSA/Ed25519 cross-certificate"), x[:36]...))
	if rsa.VerifyPKCS1v15(pub, crypto.Hash(0), d[:], x[37:37+int(x[36])]) != nil {
		return errors.New("bad cross-certificate signature")
	}
	fp := sha1.Sum(x509.MarshalPKCS1PublicKey(pub))
	if !bytes.Equal(fp[:], want.ID) {
		return errors.New("relay identity mismatch")
	}
	if want.Ed != nil && !bytes.Equal(identity, want.Ed) {
		return errors.New("relay ed25519 identity mismatch")
	}
	return nil
}

// dialLink opens TLS to the relay and runs the v4/v5 link handshake.
func dialLink(r *Relay) (net.Conn, error) {
	var raw net.Conn
	var err error
	if r.Web != nil {
		raw, err = r.Web.open()
	} else if r.Obfs != nil {
		raw, err = r.Obfs.open()
	} else {
		raw, err = dialOut(r.Addr)
	}
	if err != nil {
		return nil, err
	}
	raw.SetDeadline(time.Now().Add(25 * time.Second))
	// Tor relays use throw-away TLS certificates: authentication is done by checkCerts below.
	c := tls.Client(raw, &tls.Config{InsecureSkipVerify: true, MinVersion: tls.VersionTLS12})
	fail := func(e error) (net.Conn, error) { raw.Close(); return nil, e }
	if err := c.Handshake(); err != nil {
		return fail(err)
	}
	peer := c.ConnectionState().PeerCertificates
	if len(peer) == 0 {
		return fail(errors.New("no TLS certificate"))
	}
	if _, err := c.Write([]byte{0, 0, cellVersions, 0, 4, 0, 4, 0, 5}); err != nil {
		return fail(err)
	}
	var h [5]byte // VERSIONS reply still uses 2-byte circuit ids
	if _, err := io.ReadFull(c, h[:]); err != nil || h[2] != cellVersions {
		return fail(errors.New("no VERSIONS reply"))
	}
	if _, err := io.CopyN(io.Discard, c, int64(binary.BigEndian.Uint16(h[3:]))); err != nil {
		return fail(err)
	}
	checked := false
	for {
		_, cmd, body, err := readCell(c)
		if err != nil {
			return fail(err)
		}
		if cmd == cellCerts {
			if err := checkCerts(body, peer[0].Raw, r); err != nil {
				return fail(err)
			}
			checked = true
		}
		if cmd == cellNetinfo {
			break
		}
	}
	if !checked {
		return fail(errors.New("relay sent no CERTS"))
	}
	host, _, _ := net.SplitHostPort(r.Addr)
	info := []byte{0, 0, 0, 0, 4, 4}
	ip := net.ParseIP(host).To4()
	if ip == nil { // a bridge line may carry an IPv6 placeholder
		ip = net.IPv4zero.To4()
	}
	info = append(append(info, ip...), 0)
	if _, err := c.Write(fixedCell(0, cellNetinfo, info)); err != nil {
		return fail(err)
	}
	return c, nil
}

// ---------- circuit building ----------

func newHop(k []byte) *hop { // k = Df(20) Db(20) Kf(16) Kb(16)
	stream := func(key []byte) cipher.Stream {
		b, _ := aes.NewCipher(key)
		return cipher.NewCTR(b, make([]byte, 16))
	}
	h := &hop{enc: stream(k[40:56]), dec: stream(k[56:72]), fd: sha1.New(), bd: sha1.New()}
	h.fd.Write(k[:20])
	h.bd.Write(k[20:40])
	return h
}

func ntorStart(r *Relay) (x *ecdh.PrivateKey, onion []byte, err error) {
	if x, err = ecdh.X25519().GenerateKey(rand.Reader); err != nil {
		return
	}
	onion = append(append(append([]byte{}, r.ID...), r.Ntor...), x.PublicKey().Bytes()...)
	return
}

func ntorFinish(r *Relay, x *ecdh.PrivateKey, reply []byte) (*hop, error) {
	const proto = "ntor-curve25519-sha256-1"
	if len(reply) < 64 {
		return nil, errors.New("short ntor reply")
	}
	mac := func(msg []byte, tweak string) []byte {
		m := hmac.New(sha256.New, []byte(proto+tweak))
		m.Write(msg)
		return m.Sum(nil)
	}
	var secret []byte
	for _, peer := range [][]byte{reply[:32], r.Ntor} {
		pk, err := ecdh.X25519().NewPublicKey(peer)
		if err != nil {
			return nil, err
		}
		s, err := x.ECDH(pk)
		if err != nil {
			return nil, err
		}
		secret = append(secret, s...)
	}
	X := x.PublicKey().Bytes()
	for _, p := range [][]byte{r.ID, r.Ntor, X, reply[:32], []byte(proto)} {
		secret = append(secret, p...)
	}
	auth := mac(secret, ":verify")
	for _, p := range [][]byte{r.ID, r.Ntor, reply[:32], X, []byte(proto + "Server")} {
		auth = append(auth, p...)
	}
	if !hmac.Equal(mac(auth, ":mac"), reply[32:64]) {
		return nil, errors.New("ntor authentication failed")
	}
	k, err := hkdf.Expand(sha256.New, mac(secret, ":key_extract"), proto+":key_expand", 72)
	if err != nil {
		return nil, err
	}
	return newHop(k), nil
}

// NewCircuit builds a circuit through path. With one relay that has no ntor key, CREATE_FAST is used.
func NewCircuit(path []*Relay) (*Circuit, error) {
	conn, err := dialLink(path[0])
	if err != nil {
		return nil, err
	}
	var idb [4]byte
	rand.Read(idb[:])
	c := &Circuit{conn: conn, id: binary.BigEndian.Uint32(idb[:]) | 0x80000000, streams: map[uint16]*Stream{},
		window: 1000, ctrl: make(chan []byte, 4), done: make(chan struct{})}
	c.cond = sync.NewCond(&c.mu)
	if err := c.create(path[0]); err != nil {
		conn.Close()
		return nil, err
	}
	conn.SetDeadline(time.Time{})
	go c.readLoop()
	for _, r := range path[1:] {
		if err := c.extend(r); err != nil {
			c.fail(err)
			return nil, err
		}
	}
	return c, nil
}

func (c *Circuit) create(r *Relay) error {
	var cell []byte
	var x *ecdh.PrivateKey
	fast := make([]byte, 20)
	if r.Ntor == nil {
		rand.Read(fast)
		cell = fixedCell(c.id, cellCreateFast, fast)
	} else {
		var onion []byte
		var err error
		if x, onion, err = ntorStart(r); err != nil {
			return err
		}
		cell = fixedCell(c.id, cellCreate2, append([]byte{0, 2, 0, byte(len(onion))}, onion...))
	}
	if _, err := c.conn.Write(cell); err != nil {
		return err
	}
	for {
		id, cmd, body, err := readCell(c.conn)
		if err != nil {
			return err
		}
		if id != c.id {
			continue
		}
		switch cmd {
		case cellCreatedFast:
			seed := append(append([]byte{}, fast...), body[:20]...)
			var k []byte
			for i := byte(0); i < 5; i++ {
				d := sha1.Sum(append(seed, i))
				k = append(k, d[:]...)
			}
			if x != nil || !hmac.Equal(k[:20], body[20:40]) {
				return errors.New("bad CREATED_FAST")
			}
			c.hops = append(c.hops, newHop(k[20:92]))
			return nil
		case cellCreated2:
			if x == nil {
				return errors.New("unexpected CREATED2")
			}
			h, err := ntorFinish(r, x, body[2:66])
			if err != nil {
				return err
			}
			c.hops = append(c.hops, h)
			return nil
		case cellDestroy:
			return fmt.Errorf("circuit refused (reason %d)", body[0])
		}
	}
}

func (c *Circuit) extend(r *Relay) error {
	x, onion, err := ntorStart(r)
	if err != nil {
		return err
	}
	host, port, _ := net.SplitHostPort(r.Addr)
	var pn uint16
	fmt.Sscan(port, &pn)
	b := []byte{2, 0, 6}
	b = append(b, net.ParseIP(host).To4()...)
	b = binary.BigEndian.AppendUint16(b, pn)
	b = append(append(b, 2, 20), r.ID...)
	if len(r.Ed) == 32 {
		b[0] = 3
		b = append(append(b, 3, 32), r.Ed...)
	}
	b = append(append(b, 0, 2, 0, byte(len(onion))), onion...)
	if err := c.send(rExtend2, 0, b, nil); err != nil {
		return err
	}
	select {
	case d := <-c.ctrl:
		if len(d) < 66 {
			return errors.New("short EXTENDED2")
		}
		h, err := ntorFinish(r, x, d[2:66])
		if err != nil {
			return err
		}
		c.wmu.Lock()
		c.mu.Lock()
		c.hops = append(c.hops, h)
		c.mu.Unlock()
		c.wmu.Unlock()
		return nil
	case <-c.done:
		return c.err
	case <-time.After(30 * time.Second):
		return errors.New("extend timed out")
	}
}

// ---------- relay cells ----------

// send encrypts one relay cell for the last hop. digestOut (optional) receives the running digest.
func (c *Circuit) send(cmd byte, sid uint16, data []byte, digestOut *[]byte) error {
	c.wmu.Lock()
	defer c.wmu.Unlock()
	p := make([]byte, payloadLen)
	p[0] = cmd
	binary.BigEndian.PutUint16(p[3:], sid)
	binary.BigEndian.PutUint16(p[9:], uint16(len(data)))
	copy(p[11:], data)
	if 11+len(data)+4 < payloadLen {
		rand.Read(p[11+len(data)+4:])
	}
	c.mu.Lock()
	hops := c.hops
	c.mu.Unlock()
	last := hops[len(hops)-1]
	last.fd.Write(p)
	d := last.fd.Sum(nil)
	copy(p[5:9], d)
	if digestOut != nil {
		*digestOut = d
	}
	for i := len(hops) - 1; i >= 0; i-- {
		hops[i].enc.XORKeyStream(p, p)
	}
	cc := byte(cellRelay)
	if cmd == rExtend2 {
		cc = cellRelayEarly
	}
	c.conn.SetWriteDeadline(time.Now().Add(30 * time.Second))
	_, err := c.conn.Write(fixedCell(c.id, cc, p))
	return err
}

// recognise removes onion layers; returns the digest when the cell belongs to some hop.
func (c *Circuit) recognise(p []byte) []byte {
	c.mu.Lock()
	hops := c.hops
	c.mu.Unlock()
	for _, h := range hops {
		h.dec.XORKeyStream(p, p)
		if p[1] != 0 || p[2] != 0 {
			continue
		}
		state, err := h.bd.(encoding.BinaryMarshaler).MarshalBinary()
		if err != nil {
			return nil
		}
		var got [4]byte
		copy(got[:], p[5:9])
		copy(p[5:9], []byte{0, 0, 0, 0})
		h.bd.Write(p)
		d := h.bd.Sum(nil)
		if bytes.Equal(d[:4], got[:]) {
			return d
		}
		h.bd.(encoding.BinaryUnmarshaler).UnmarshalBinary(state)
		copy(p[5:9], got[:])
	}
	return nil
}

func (c *Circuit) readLoop() {
	for {
		id, cmd, p, err := readCell(c.conn)
		if err != nil {
			c.fail(err)
			return
		}
		if id != c.id {
			continue
		}
		if cmd == cellDestroy {
			c.fail(fmt.Errorf("circuit destroyed (reason %d)", p[0]))
			return
		}
		if cmd != cellRelay && cmd != cellRelayEarly {
			continue
		}
		digest := c.recognise(p)
		n := int(binary.BigEndian.Uint16(p[9:]))
		if digest == nil || n > relayData {
			c.fail(errors.New("unrecognised relay cell"))
			return
		}
		rc, sid, data := p[0], binary.BigEndian.Uint16(p[3:]), p[11:11+n]
		c.mu.Lock()
		s := c.streams[sid]
		switch rc {
		case rData:
			c.recvd++
			ack := c.recvd%100 == 0
			c.mu.Unlock()
			if ack { // authenticated SENDME v1
				c.send(rSendme, 0, append([]byte{1, 0, 20}, digest...), nil)
			}
			if s != nil {
				select {
				case s.in <- data:
				default:
					c.fail(errors.New("relay ignored the stream window"))
					return
				}
			}
			continue
		case rSendme:
			if sid == 0 {
				c.window += 100
			} else if s != nil {
				s.window += 50
			}
			c.cond.Broadcast()
		case rConnected:
			if s != nil {
				s.connected <- nil
			}
		case rEnd:
			if s != nil {
				reason := byte(0)
				if n > 0 {
					reason = data[0]
				}
				delete(c.streams, sid)
				s.close(fmt.Errorf("stream closed by exit (reason %d)", reason))
				c.cond.Broadcast()
			}
		case rExtended2:
			select {
			case c.ctrl <- data:
			default:
			}
		case rTruncated:
			c.mu.Unlock()
			c.fail(errors.New("circuit truncated"))
			return
		}
		c.mu.Unlock()
	}
}

func (c *Circuit) fail(err error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.err != nil {
		return
	}
	c.err = err
	c.conn.Close()
	close(c.done)
	for _, s := range c.streams {
		s.close(err)
	}
	c.streams = map[uint16]*Stream{}
	c.cond.Broadcast()
}

func (c *Circuit) Alive() bool {
	select {
	case <-c.done:
		return false
	default:
		return true
	}
}

// ---------- streams ----------

type Stream struct {
	c         *Circuit
	id        uint16
	in        chan []byte
	connected chan error
	closed    chan struct{}
	once      sync.Once
	err       error
	buf       []byte
	window    int
	consumed  int
}

func (s *Stream) close(err error) {
	s.once.Do(func() { s.err = err; close(s.closed) })
}

// Open starts a stream; target "" means a directory stream, else "host:port" resolved by the exit.
func (c *Circuit) Open(target string) (*Stream, error) {
	s := &Stream{c: c, in: make(chan []byte, 600), connected: make(chan error, 1), closed: make(chan struct{}), window: 500}
	c.mu.Lock()
	if c.err != nil {
		c.mu.Unlock()
		return nil, c.err
	}
	c.nextID++
	s.id = c.nextID
	c.streams[s.id] = s
	c.mu.Unlock()
	cmd, body := byte(rBeginDir), []byte(nil)
	if target != "" {
		cmd, body = rBegin, append([]byte(target), 0, 0, 0, 0, 0)
	}
	if err := c.send(cmd, s.id, body, nil); err != nil {
		c.fail(err)
		return nil, err
	}
	select {
	case <-s.connected:
		return s, nil
	case <-s.closed:
		return nil, s.err
	case <-time.After(20 * time.Second):
		s.Close()
		return nil, errors.New("stream timed out")
	}
}

func (s *Stream) Read(p []byte) (int, error) {
	if len(s.buf) == 0 {
		select {
		case s.buf = <-s.in:
		default:
			select {
			case s.buf = <-s.in:
			case <-s.closed:
				select {
				case s.buf = <-s.in:
				default:
					return 0, io.EOF
				}
			}
		}
		s.consumed++
		if s.consumed%50 == 0 {
			s.c.send(rSendme, s.id, nil, nil)
		}
	}
	n := copy(p, s.buf)
	s.buf = s.buf[n:]
	return n, nil
}

func (s *Stream) Write(p []byte) (int, error) {
	total := 0
	for len(p) > 0 {
		c := s.c
		c.mu.Lock()
		for (s.window <= 0 || c.window <= 0) && c.err == nil {
			select {
			case <-s.closed:
				c.mu.Unlock()
				return total, io.ErrClosedPipe
			default:
			}
			c.cond.Wait()
		}
		if c.err != nil {
			c.mu.Unlock()
			return total, c.err
		}
		s.window--
		c.window--
		c.mu.Unlock()
		n := min(len(p), relayData)
		if err := c.send(rData, s.id, p[:n], nil); err != nil {
			c.fail(err)
			return total, err
		}
		p, total = p[n:], total+n
	}
	return total, nil
}

func (s *Stream) Close() error {
	c := s.c
	c.mu.Lock()
	_, open := c.streams[s.id]
	delete(c.streams, s.id)
	c.mu.Unlock()
	if open {
		c.send(rEnd, s.id, []byte{6}, nil)
	}
	s.close(io.EOF)
	c.cond.Broadcast()
	return nil
}
