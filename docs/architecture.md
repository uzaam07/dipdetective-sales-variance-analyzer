# Architecture

The architecture lives in [`../ARCHITECTURE.md`](../ARCHITECTURE.md). One file, so it cannot drift.

In one line: a React site and one FastAPI process. The engine (pandas, no I/O) does the maths and writes the words. Routes decide who may see what.
