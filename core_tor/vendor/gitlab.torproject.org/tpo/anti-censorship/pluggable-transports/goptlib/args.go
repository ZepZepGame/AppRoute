// Package pt is a minimal stand-in for goptlib: obfs4 only needs the Args type.
// Written for sm-tor; it is not the original goptlib.
package pt

// Args are the key=value parameters of a bridge line.
type Args map[string][]string

// Get returns the first value of key.
func (a Args) Get(key string) (string, bool) {
	if v := a[key]; len(v) > 0 {
		return v[0], true
	}
	return "", false
}

// Add appends a value to key.
func (a Args) Add(key, value string) { a[key] = append(a[key], value) }
