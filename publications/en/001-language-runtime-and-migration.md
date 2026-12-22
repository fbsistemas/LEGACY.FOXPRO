# Microsoft FoxPro 2.6a for Windows: Language, Runtime Architecture and Migration Engineering

**LEGACY.FOXPRO — Publication 001 — Edition 0.1.0 — December 22, 2026**

Facundo Barú (FBSistemas), project and research with AI assistance.

[Edición en español](../es/001-language-runtime-and-migration.md) · [Index](README.md)

## Abstract

Migrating a FoxPro application is not a matter of translating each statement into another language. It requires identifying business rules embedded in source code, data, indexes, runtime state and human procedures, while preserving what is not yet understood. This article proposes a reproducible method and introduces FoxPro 2.6a for Windows. It is neither an official manual nor an exhaustive language reference.

**Evidence:** D = documented in historical sources; P = engineering proposal; V = verification pending; T = executed synthetic test. The FoxPro examples are original teaching examples; they were not executed with the original runtime. Historical Microsoft notes were consulted through public archives; their examples are not reproduced. References to 2.6 and 2.5 are distinguished from those to 2.6a. All examples and data in this publication are synthetic.

## 1. Historical context and execution model

FoxPro 2.6a for Windows belongs to the pre-Visual FoxPro xBase family. The version history and 2.6a patch are documented in [1–2]. Do not assume that a command, property, data type or object model found in Visual FoxPro 9 existed in 2.6a.

An application's state can be represented conceptually (P) as:

- active work area and open work areas;
- table aliases, each record pointer, order and filters;
- relations between work areas;
- memory variables, procedures and execution stack;
- SET options, directory, paths and screen reading state;
- files, printers and external processes.

The same statement may have different effects depending on that state. Analysis begins by recording the context before each operation, not just its command name. Microsoft documented a work-area context difference in BROWSE between 2.6 and 2.6a [5].

## 2. Introduction to the language

| Family | Examples | Migration question |
|---|---|---|
| Control flow | IF/ELSE/ENDIF, DO WHILE/ENDDO, FOR/ENDFOR, DO CASE/ENDCASE, SCAN/ENDSCAN | Which paths reach a mutation? |
| Table operations | SELECT, USE, GO TOP, SKIP, SEEK, LOCATE | Which work area and order are in effect? |
| State | SET ORDER, SET FILTER, SET RELATION, SET EXACT, SET DELETED | Which settings change the result? |
| Records | APPEND BLANK, REPLACE, SCATTER, GATHER, DELETE, RECALL | Does this change a buffer, a record or a table? |
| Procedures | DO, PROCEDURE, FUNCTION, RETURN, PRIVATE, PUBLIC | Which values and work areas change across a call? |
| Interface | @ ... SAY, @ ... GET, READ, VALID, WHEN | Which interaction triggers validation or persistence? |
| Output | REPORT FORM, COPY TO, RUN | Is it a query, export or external side effect? |

These names form a study map, not a complete grammar or a declaration of equivalence to another language. Comments, strings, line continuations, macros and generator directives require lexical processing beyond simple regular expressions. For example, REPLACE inside a string is not itself a write. Macro substitution with & can generate expressions or targets that static analysis cannot determine.

### 2.1 Work areas, aliases and searching

The example assumes a synthetic ITEMS.DBF table with a C(6) CODE field, a character LABEL field and a pre-existing CODE index tag on the CODE field. It should be run only in a laboratory copy.

```foxpro
SELECT 0
USE items ALIAS itemset
SET ORDER TO TAG code
SET EXACT ON
SET DELETED ON
SEEK "000001"
IF FOUND()
    ? itemset.label
ELSE
    ? "No match"
ENDIF
```

Work-area SELECT differs from SQL SELECT. An indexed search depends on its key expression and order; do not substitute the nearest record for a successful match. Distinguish successful search, record-pointer position, deleted record and duplicate. The example exercises only the simple path (V). Q124880 documents a numeric FIND problem in 2.6a [6]; using SEEK still calls for testing collation and types. Q119898 shows that a filter expression can depend on a variable that is no longer available [7].

For SET RELATION, record the parent area, expression, child alias, child index, record positioning, actual cardinality and any SET SKIP. Navigational relationships are not automatically relational foreign keys. A procedure can change the active area. When analysis merges two paths with conflicting states, keep the state unknown and investigate rather than selecting the first one.

### 2.2 Memory and writes

SCATTER and GATHER are command families connecting record values and memory storage; identify their variants, field selection and clauses. Separate loading values, editing them and persisting changes. m.name marks a memory variable; alias.field identifies a field. Never infer that a variable sharing a field's name necessarily has its value. PRIVATE and PUBLIC affect availability; investigate parameters, errors, callbacks and indirect calls.

Future tests should measure what is saved if a user cancels, if the second write in a sequence fails or if another operator changes a record between reading and confirmation. Investigate RLOCK/FLOCK and shared/exclusive opening per workflow. Do not attribute unproven atomicity to a sequence of APPEND/REPLACE statements.

## 3. Screens, menus, reports and Win16

The Screen Builder generates screen code; generator directives and READ participate in execution [8]. Recovering a form's coordinates is not enough. Identify setup, GET, WHEN, VALID, READ, refresh routines and cleanup; test keyboard use, focus changes, cancellation and saving. Q129958 describes specific behavior when hiding a window in 2.6a [9]. This illustrates why the precise release matters.

| Files | Preserve |
|---|---|
| PRG / FXP | Source and compiled code |
| SCX / SCT; SPR / SPX | Screen designs, memos and generated programs |
| MNX / MNT; MPR / MPX | Menu designs and programs |
| FRX / FRT | Report layouts and associated texts/expressions |
| PJX / PJT; APP / EXE | Projects, memos and built artifacts |

The historical extension reference [3] covers several versions; confirm file extension, content and dependencies in each case. Preserve designs and generated source independently. Do not regenerate over a sole copy, which may include manual changes. A button labeled "Print" may contain writes before or after REPORT FORM (P: look for these operations rather than assuming every application contains them).

The 16-bit Windows layer can involve dialogs, printing, file access, libraries and external applications. Q131634 documents RUN /N and Windows calls through FOXTOOLS in 2.6a [10]; Q108429 documents the bridge to 16-bit DLLs and distinguishes the later Visual FoxPro solution [13]. Record each integration's arguments, dependencies and contract without mapping every xBase statement to a specific Win16 call. NTVDM belongs to 32-bit x86 Windows NT; Microsoft states that it is unavailable on x64/ARM [12]. This does not mean that alternative virtualization approaches are impossible. The proposed migration eliminates that dependency rather than replicating the operating system.

## 4. Storage and integrity

DBF stores structure and records; FPT can hold table memos; CDX/IDX represent indexes. A missing memo file does not establish that the corresponding fields are empty [11]. Q98743 describes structural DBF header fields [4]. In the classic profile discussed in that reference, zero-based offsets 4–7, 8–9 and 10–11 hold the declared record count, data start offset and record width respectively. Interpret integers as little-endian and validate version, boundaries and descriptor terminator; never assume a later Visual FoxPro byte layout without identifying the dialect.

Preservation approach (P):

1. With authorization, capture dependent files from a consistent snapshot without concurrent writers, or use a verified consistent backup mechanism.
2. Record SHA-256, length, relative path and provenance. Keep immutable originals.
3. Parse the header, descriptors, physical records, deletion markers and trailing bytes. If declared and physical counts differ, diagnose without truncating to "fix" them.
4. Retain original types and values until encoding is confirmed. Distinguish blank, invalid, zero, false and absent. Use exact decimal values for money.
5. For memos, preserve pointers, sizes and diagnostics; validate block boundaries and lengths using bounded reads. Do not routinely load huge files into memory. A complete FPT parser is outside this edition; version-specific profiles remain pending.
6. Document TAG expressions, filters, sort order and collation. Preserve original indexes; build new SQL indexes from verified rules instead of copying physical pages.
7. Compare counts, hashes, records, references and values. Do not run PACK, ZAP, REINDEX or header repairs on the sole copy.

## 5. Executed example: a modern exact-lookup contract

Consider a fictional system with six-digit ASCII string identifiers and implicit leading zero padding on input. Rejecting 000000 is a decision for this example, not a FoxPro rule. The following Python code models an in-memory target contract; it is not a DBF reader or an emulator of SEEK, SET EXACT or SET NEAR.

```python
def lookup(code, records):
    if not isinstance(code, str) or not (1 <= len(code) <= 6) or not code.isascii() or not code.isdecimal():
        return "invalid", []
    key = code.zfill(6)
    if key == "000000":
        return "invalid", []
    active = [r for r in records if r["key"] == key and not r["deleted"]]
    return ("missing" if not active else "unique" if len(active) == 1 else "ambiguous"), active

records = [
    {"key": "000001", "deleted": False},
    {"key": "000002", "deleted": False},
    {"key": "000002", "deleted": False},
    {"key": "000003", "deleted": True},
]
for value, expected in [
    ("1", "unique"), ("000001", "unique"), ("2", "ambiguous"),
    ("3", "missing"), ("4", "missing"), ("0", "invalid"), ("1e2", "invalid"),
    ("1234567", "invalid"), ("-1", "invalid"), ("١", "invalid"), (1, "invalid")
]:
    assert lookup(value, records)[0] == expected, (value, expected)
print("11 synthetic assertions passed")
```

**T:** 11 assertions executed in Python, all passed. They cover normalization, missing records, duplicates, deleted records and invalid characters. The ambiguous state does not select the first match. FoxPro was not executed to establish equivalence. In a real database, replace the in-memory search with a parameterized query, subject to the domain's constraints and permissions.

## 6. Verifiable migration methodology

| Step | Verifiable deliverable |
|---|---|
| Preserve | Manifest, snapshot and tested restore |
| Inventory | Extensions, hashes, sources and variants |
| Interpret | Versioned dictionary, partial parser and limitations |
| Trace | Call graph, work areas and candidate reads/writes |
| Recover | Rules with source/line references and states |
| Resolve | Operational decisions and conflicting evidence |
| Model | Lossless staging schema and separate domain model |
| Build | Transactions, concurrency control, permissions and audit |
| Compare | Source fixtures, results, reports and effects |
| Cut over | Rehearsal, backup, approval and lossless rollback |

AI can help discover patterns and prioritize questions; it must never arbitrarily decide which historical copy is current, invent missing data, or claim an unexecuted test succeeded. Human review determines which behavior remains useful and which defects are corrected deliberately. The intended outcome is approved functional equivalence, not imitation of every bug.

Comparative tests pending (V): vary SET DELETED/EXACT/NEAR/ORDER; duplicates and partial keys; variable-dependent filters; context after DO/READ; cancellation, write failure and concurrency; output filters and totals; snapshot restore. Record runtime, version, configuration, fixture and outcome; a synthetic modern result cannot replace an isolated legacy oracle. At final cutover, stop legacy writes, capture, reconcile, obtain acceptance and enable the new system. Once new writes occur, any return must preserve and reconcile those changes.

## 7. Limitations

This is an introduction and engineering framework. It does not cover every clause, binary format, platform difference, compiled artifact, error, macro behavior or index semantic. FoxPro 2.6a requires testing in an authorized laboratory. No Microsoft binaries, proprietary manuals, client source code or real data are published. Licenses for future publications will be agreed separately.

## References

1. Microsoft, KB Q109843, [FoxPro and FoxBASE version history](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/109843).
2. Microsoft, KB Q102893, [FoxPro 2.6a patch information](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/102893).
3. Microsoft, KB Q86907, [Fox database file extensions](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/86907).
4. Microsoft, KB Q98743, [DBF header structure](https://jeffpar.github.io/kbarchive/kb/098/Q98743/).
5. Microsoft, KB Q119902, [Work-area context in BROWSE; correction in 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/119902).
6. Microsoft, KB Q124880, [FIND defect in FoxPro 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/124880).
7. Microsoft, KB Q119898, [Filter expressions and variable lifetime](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/119898).
8. Microsoft, KB Q126938, [Screen Builder and generated READ](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/126938).
9. Microsoft, KB Q129958, [READ-level behavior when hiding a window](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/129958).
10. Microsoft, KB Q131634, [RUN /N and FOXTOOLS in 2.6a](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/131634).
11. Microsoft, KB Q105320, [Missing memo sidecar](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/105320).
12. Microsoft Learn, [NTVDM and 16-bit app support](https://learn.microsoft.com/en-us/windows/compatibility/ntvdm-and-16-bit-app-support).
13. Microsoft, KB Q108429, [FOXTOOLS and Windows DLL calls](https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/108429).

