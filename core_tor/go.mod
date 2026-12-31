module smtor

go 1.24

require (
	gitlab.com/yawning/obfs4.git v0.0.0
	gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/goptlib v1.5.0
)

require (
	filippo.io/edwards25519 v1.0.0 // indirect
	github.com/dchest/siphash v1.2.3 // indirect
	gitlab.com/yawning/edwards25519-extra v0.0.0-20231005122941-2149dcafc266 // indirect
	golang.org/x/crypto v0.14.0 // indirect
	golang.org/x/net v0.17.0 // indirect
	golang.org/x/sys v0.13.0 // indirect
)

// The sources are in vendor/, so the build needs no network.
replace (
	filippo.io/edwards25519 => ../deps/edwards25519
	github.com/dchest/siphash => ../deps/siphash
	gitlab.com/yawning/edwards25519-extra => ../deps/edwards25519-extra
	gitlab.com/yawning/obfs4.git => ../deps/obfs4
	gitlab.torproject.org/tpo/anti-censorship/pluggable-transports/goptlib => ../deps/goptlib
	golang.org/x/crypto => ../deps/crypto
	golang.org/x/net => ../deps/net
	golang.org/x/sys => ../deps/sys
)
