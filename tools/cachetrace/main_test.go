package main

import (
	"bytes"
	"encoding/csv"
	"os"
	"strconv"
	"testing"
)

func TestAgainstSnapshot(t *testing.T) {
	f, err := os.Open("../../data/classroom.csv")
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	rows, err := csv.NewReader(f).ReadAll()
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != 6 {
		t.Fatal("unexpected fixture size")
	}
	for _, row := range rows[1:] {
		d, _ := strconv.Atoi(row[0])
		c := simulate(d, 16, 8192)
		if strconv.Itoa(c.hits) != row[7] || strconv.Itoa(c.misses) != row[6] || c.evicted != 0 {
			t.Fatalf("documents=%d, got %d hits and %d misses", d, c.hits, c.misses)
		}
	}
}

func TestEvictionBoundary(t *testing.T) {
	for _, d := range []int{1, 2, 4, 8, 16} {
		// Each reader touches 512 different blocks. The next reference to a
		// document block follows exactly 512*d - 1 intervening distinct blocks.
		below := simulate(d, 32, d*512-1)
		enough := simulate(d, 32, d*512)
		if below.hits != 0 || enough.hits != (32-d)*prefixBlocks {
			t.Errorf("boundary for %d", d)
		}
		if len(enough.entries) > d*512 || enough.evicted+len(enough.entries) != enough.misses {
			t.Fatal("capacity accounting")
		}
	}
}

func TestNoStorage(t *testing.T) {
	c := simulate(1, 2, 0)
	if c.hits != 0 || c.misses != 1024 || c.evicted != 0 || len(c.entries) != 0 {
		t.Fatal("zero capacity")
	}
}

func TestInputAndCSV(t *testing.T) {
	var b bytes.Buffer
	if err := run([]string{"-requests", "0"}, &b); err == nil {
		t.Fatal("accepted empty workload")
	}
	if err := run([]string{"-blocks", "-1"}, &b); err == nil {
		t.Fatal("negative capacity")
	}
	if err := run([]string{"-requests", "1"}, &b); err != nil {
		t.Fatal(err)
	}
	if !bytes.Contains(b.Bytes(), []byte("1,1,2048,0,512,0,0.0000")) {
		t.Fatal(b.String())
	}
}
