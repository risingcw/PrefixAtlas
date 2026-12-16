// Command cachetrace replays the classroom's block sequence under a bounded
// least-recently-used policy. The simulation is serial, without pinned blocks.
package main

import (
	"container/list"
	"encoding/csv"
	"flag"
	"fmt"
	"io"
	"os"
	"strconv"
)

type key struct {
	owner    int // >=0 is a document. Negative owners are unique reader suffixes.
	position int
}

type lru struct {
	limit                 int
	queue                 list.List
	entries               map[key]*list.Element
	hits, misses, evicted int
}

func (c *lru) touch(k key) {
	if e := c.entries[k]; e != nil {
		c.hits++
		c.queue.MoveToFront(e)
		return
	}
	c.misses++
	if c.limit == 0 {
		return
	}
	if c.queue.Len() == c.limit {
		tail := c.queue.Back()
		delete(c.entries, tail.Value.(key))
		c.queue.Remove(tail)
		c.evicted++
	}
	c.entries[k] = c.queue.PushFront(k)
}

const (
	prefixBlocks  = 384 // 6144 tokens / 16
	privateBlocks = 128 // 2048 tokens / 16
)

func simulate(documents, requests, capacity int) *lru {
	c := &lru{limit: capacity, entries: make(map[key]*list.Element)}
	for i := 0; i < requests; i++ {
		for j := 0; j < prefixBlocks; j++ {
			c.touch(key{i % documents, j})
		}
		for j := 0; j < privateBlocks; j++ {
			c.touch(key{-1 - i, j})
		}
	}
	return c
}

func run(args []string, out io.Writer) error {
	f := flag.NewFlagSet("cachetrace", flag.ContinueOnError)
	requests := f.Int("requests", 16, "number of serialized requests, 1..4096")
	capacity := f.Int("blocks", 2048, "cache capacity in 16-token blocks, 0..65536")
	if err := f.Parse(args); err != nil {
		return err
	}
	if f.NArg() != 0 || *requests < 1 || *requests > 4096 || *capacity < 0 || *capacity > 65536 {
		return fmt.Errorf("expected -requests 1..4096 and -blocks 0..65536")
	}
	w := csv.NewWriter(out)
	if err := w.Write([]string{"documents", "requests", "capacity_blocks", "hits", "misses", "evictions", "hit_pct"}); err != nil {
		return err
	}
	for _, d := range []int{1, 2, 4, 8, 16} {
		if d > *requests {
			break
		}
		c := simulate(d, *requests, *capacity)
		row := []string{strconv.Itoa(d), strconv.Itoa(*requests), strconv.Itoa(*capacity),
			strconv.Itoa(c.hits), strconv.Itoa(c.misses), strconv.Itoa(c.evicted),
			fmt.Sprintf("%.4f", 100*float64(c.hits)/float64(c.hits+c.misses))}
		if err := w.Write(row); err != nil {
			return err
		}
	}
	w.Flush()
	return w.Error()
}

func main() {
	if err := run(os.Args[1:], os.Stdout); err != nil {
		if err == flag.ErrHelp {
			return
		}
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
