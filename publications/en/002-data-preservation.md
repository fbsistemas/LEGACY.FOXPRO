# FoxPro 2.6a: Data Architecture and Lossless Preservation

**LEGACY.FOXPRO — Publication 002 — Edition 0.1.0 — December 22, 2026**

Facundo Barú (FBSistemas), project and research with AI assistance.

[Edición en español](../es/002-data-preservation.md) · [Index](README.md) · [Publication 001](001-language-runtime-and-migration.md)

## Abstract

The migration unit of an xBase application is not necessarily a single DBF. A table, its memos, indexes and code may form a set whose meaning depends on the capture time. Exporting only active rows to CSV can lose deletion markers, original representations, memo pointers and index expressions. This publication describes the classic profile and proposes a preservation layer before interpreting or transforming data.

**Evidence:** D = historical documentation; P = engineering proposal; T = executed synthetic experiment; V = verification pending in real FoxPro 2.6a. This is not a universal DBF dialect reference, production reader or exhaustive FPT/CDX specification.

## 1. The logical preservation unit

| Artifact | Main content | Risk of separating it |
|---|---|---|
| DBF | Structure, physical records and references | Lost relations or erroneous interpretation |
| FPT | Variable-length memo and other content | Unresolved pointers or content from another snapshot |
| CDX | Compound indexes and tags | Loss of ordering, expressions or actual selection |
| IDX | Separate index | Confusing its behavior with CDX |
| PRG / SPR / MPR | Rules that open, query and mutate data | Missing the usage context |

A DBF opening successfully does not prove that the copy is healthy. An FPT may belong to another revision: an apparently valid pointer can identify different content. Q105320 illustrates the memo sidecar dependency when accessing data from another application [6]. Q114278 documents a specific 2.6/2.6a case in which reopening a table with IDX changes the first instance's order; this behavior was not observed there with CDX [4].

## 2. Anatomy of a classic DBF

D: Q98743 describes FoxPro headers, including classic variants [1]. The following table identifies relevant zero-based offsets for the profile examined. Do not automatically extend it to Visual FoxPro or dBASE.

| Hex offset | Bytes | Interpretation |
|---|---:|---|
| 00 | 1 | Format identifier (0x03 without memo in several dialects; 0xF5 FoxPro with memo) |
| 01–03 | 3 | Last-update date components |
| 04–07 | 4 | Declared record count, little-endian |
| 08–09 | 2 | Data start offset, little-endian |
| 0A–0B | 2 | Record width, little-endian |
| 1C | 1 | Structural index indicator in the documented profile [1] |
| 20... | variable | Field descriptors, 32 bytes each |
| after descriptors | 1 | 0x0D terminator |

The physical record starts with a marker: 0x20 active, 0x2A marked for deletion. Preserve both without promoting a deleted record into operational data. Do not treat the visible count under SET DELETED as a physical count. Physical position is not a stable business key across snapshots. PACK can remove and reorganize records; ZAP empties a table. Never run either on originals [5].

For the classic profile without extensions, the validation formula is:

```text
declared_end = data_start + declared_count * record_width
record_i = data_start + (i - 1) * record_width   # i starts at 1
```

Validate bounds before access. Extra bytes may represent a terminator, extensions or anomalies: do not automatically infer additional records. If the declared end exceeds file size, report a diagnostic. Never edit the counter to hide discrepancies. Matching hashes establish byte identity, not authenticity, a common capture date or meaning.

### 2.1 Descriptors and types

Each classic descriptor contains a name, type code and dimensions; see [1] for width interpretation by type. In this profile M(10) contains a reference, not text. Larger widths, General/Picture types and other extensions require explicit handling.

| Type | Proposed target policy |
|---|---|
| C | Preserve bytes, spaces, confirmed code page and decoded value |
| N | Exact decimal and scale; distinguish blank, zero, invalid and overflow |
| D | Date and original representation; do not invent dates for blank/invalid values |
| L | Preserve the byte and interpreted state; unknown is not false |
| M | Preserve reference and resolution state; retain memo bytes separately |

Do not convert C codes to integers for convenience. "000012" may be an identity with meaningful width. Do not infer encoding from the operating system opening the copy. Test accents and special characters with authorized values.

## 3. FPT: pointers, blocks and contents

Microsoft's historical note [2] distinguishes FoxPro and dBASE IV memo headers in a 2.6 conversion defect corrected in 2.6a. Community format notes [3] describe a 512-byte FPT header and block organization for FoxPro 2.x. Verify their descriptions against files from each version.

| Position | FPT profile studied |
|---|---|
| 0–3 | Next free block reference |
| 6–7 | Block size in bytes |
| Block addressed by pointer | Content header: type (4 bytes), length (4 bytes), body |

Binary integers in this FPT profile are big-endian, unlike the DBF geometry fields above. Multiply the block number by block size to determine the offset; do not add 512 a second time. The file header occupies 512 bytes; the first usable block depends on block dimensions. The experiment supports only 512-byte blocks and text type 1. Treat other sizes and content as unsupported until verified, not automatically corrupt.

The synthetic table's ASCII M(10) reference is interpreted as a nonnegative decimal integer. No reference is distinct from a present zero-length memo. Never confuse FPT with DBT or reuse an old pointer after compaction. Preserve declared length and type even when interpretation fails.

### 3.1 Resolution states (P)

| State | Meaning |
|---|---|
| no_pointer | No reference according to the profile |
| resolved | Content recovered, including zero-length body |
| missing_sidecar | Companion file missing |
| invalid_pointer | Representation not recognized by the profile |
| out_of_bounds | Block lacks a complete header within the file |
| truncated_memo | Declared length exceeds available bytes |
| unsupported_fpt / unsupported_type | Unimplemented variant |
| size_limit | Teaching example limit, not necessarily a source error |

Inspect large files through bounded offset/length reads and system metadata, not unrestricted full-file reads. The demonstration uses in-memory bytes **only because the synthetic files are tiny**. For a real migrator, block allocation, shared references, overlapping extents and orphan pointers require further diagnostics. Do not execute or render unknown objects.

## 4. CDX and IDX: reconstruct meaning, not pages

CDX stores index tags; IDX represents a separate index. Q98743 describes a structural CDX indicator [1], and Q114278 warns about specific operational differences [4]. This article does not decode CDX nodes.

For each index, recover from sources, authorized metadata or isolated execution:

- tag name, key expression and result type;
- ascending/descending order and collation;
- inclusion filter, duplicate and deletion rules;
- SET ORDER, SET EXACT/NEAR, inter-area relations and SEEK conditions;
- existence, equality, order and cardinality tests.

Derive the modern index from the verified rule. Test a compound expression before translating it into a SQL function. Do not confuse a historical UNIQUE index with a domain uniqueness constraint. An index may omit records that still need preservation.

## 5. Reproducible experiment (T)

[preservation_demo.py](../../examples/002/preservation_demo.py) builds an artificial in-memory profile using the offsets examined. It requires no FoxPro or external files. Run with Python 3:

```sh
python examples/002/preservation_demo.py
```

| Synthetic property | Value |
|---|---:|
| Fields | 2 (CODE C(6), NOTE M(10)) |
| DBF header | 97 bytes |
| Record width | 17 bytes |
| Physical records | 5 |
| Active / deleted | 4 / 1 |
| DBF size | 183 bytes |
| FPT size | 1536 bytes |

The first row and deleted row point to the same memo. One row lacks a reference, another has an out-of-bounds pointer, and another points to a zero-length body. Testing preserves all five rows and reconstructs the DBF byte for byte, checking SHA-256. All 14 tests passed: these include truncation, count mismatch, unknown deletion marker, unsupported block size and memo type, and missing FPT. Only the synthetic generator is published, not a real database.

**Important limitation:** the files were constructed programmatically, not by FoxPro 2.6a. A round-trip test establishes our geometry and contract, not runtime interoperability. The program rejects other layouts and is neither a universal importer nor a repair tool. It does not reconstruct full FPT/CDX files.

## 6. Proposed migration architecture (P)

Separate layers:

1. **Original:** immutable files, manifest with hash, path, size and consistent snapshot.
2. **Physical staging:** header, descriptors, records, snapshot-local recno, marker, trailer, bytes and pointers.
3. **Resolution:** field interpretation, memos, candidates, repeated codes and unresolved links.
4. **Domain:** normalized entities, independent keys, verified constraints, relations and audit.
5. **Reconciliation:** compare counts, hashes, values, links, reports and effects; investigate every exception.

Every promoted value should retain provenance to snapshot, file, record number, field and mapping version. An issue table is not a trash bin: preserve the reason and prevent unauthorized promotion.

For operational capture, agree on a maintenance window or consistent capture mechanism, stop writers when appropriate, verify copies and restoration before proceeding. Do not improvise bidirectional synchronization. After accepting new writes in the target, returning to the legacy system requires preserving and reconciling the delta.

## 7. Next verifications (V)

Generate tables in real FoxPro with different block sizes, empty text, long content, deletion markers, structural and separate indexes, duplicate keys, reindexing and PACK on copies. Compare bytes and navigation behavior. Investigate collation, unsupported formats and bounded reading of real FPT files in an authorized laboratory. The synthetic test does not replace these verifications.

## References

1. Microsoft, [KB Q98743 — DBF header structure](https://jeffpar.github.io/kbarchive/kb/098/Q98743/), applicable to FoxPro 2.x and specified Visual FoxPro versions. Consult the dialect-specific caveats.
2. Microsoft, [KB Q114146 — Memo block size conversion defect](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/114146), 2.6 and correction in 2.6a.
3. [Xbase File Format Description](https://unpkg.com/dbffile@1.12.0/doc/xbase-file-format-description.html), community historical format notes, FPT section. Secondary source; verify variants independently.
4. Microsoft, [KB Q114278 — Table loses order when used again](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/114278), 2.6/2.6a, IDX versus CDX.
5. Microsoft, [KB Q135616 — Record removal commands](https://ftp.zx.net.nz/pub/Patches/ftp.microsoft.com/MISC/KB/en-us/135/616.HTM), historical archive; do not run its destructive examples on originals.
6. Microsoft, [KB Q105320 — Missing memo file](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/105320), historical ODBC case.
