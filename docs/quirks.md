# Quirks and how they are held

A quirk is anything that makes two correct outputs differ. It is also anything the hosts must copy from the real system. Each
entry says what happens, how it is handled, what the handling could hide and which test holds it. All tests named here
are in `tools/test_checks.py` unless another file is given. They need no vendor software (Python, capstone and a gcc that builds 32 and 64-bit) and run in CI. A test there
fails when a mask or a test is missing from this page.

A mask is only applied to a tool whose spec asks for it in `volatile`.

## The original writes memory it never set

| Quirk | Handling | Could hide | Test |
|---|---|---|---|
| LINK 5.30 `/CO`: write bit of each CodeView segment map entry | mask `cv-segmap-write` (`link.json`) blanks bit 1 of the flags in `sstSegMap`, NB08/NB09 only | a wrong write bit in that map | `test_segmap_write_bit_only`, `test_segmap_leaves_other_bytes` |
| TLIB 4.5 `/E`: last two bytes of the library | mask `tlib-dictionary-tail` (`borland-tlib-4.5-r.json`) | a wrong value in those two bytes | `test_tlib_tail` |
| 32-bit Microsoft linkers: heap addresses in PDB files | not masked. `tools/checks/linkdiff.py` sorts them | a wrong word where both values look like addresses | `test_linker_padding_sorter` |
| Incremental linking: `.ILK` and `.PDB` files hold LINK's heap pointers. Pointers into the `.ILK` mapping itself are the same on both sides | not masked. Sorted by `linkdiff.py` | a wrong word where both values look like addresses | `test_ilk_heap_pointers` |
| Incremental linking: up to two `.ILK` words just before a string hold a leftover pointer in the original (`0x00a10098` in SP5; in 5.0, `0x003e0368` and `0x003e0338`, which read `0xbaadf00d` under `WINEDEBUG=warn+heap`: unset heap) | not masked. Accepted where the host's word is zero | those words | `test_ilk_pointer_left_before_a_string` |
| 6.0 RTM LINK copies unset stack memory into `.ILK` records, at odd offsets (43 places in the jobs run) | not masked. Accepted where Wine's stack address faces the host's | a wrong value between two such ranges | `test_ilk_unaligned_stack_pointer` |
| 5.0 LINK leaves the padding of section contribution records in the `.PDB` unset on a relink (under `WINEDEBUG=warn+heap` the upper half reads `0xbaad`) | not masked. Accepted where the field matches and the host's padding is zero | a wrong field where both words look like addresses, which the address rule accepts first | `test_pdb_section_contribution_padding` |
| LINK 7.10: up to three bytes between a symbol's name and the next record in a `.PDB`. The last one is the top byte of a stack address | not masked. Accepted by `linkdiff.py` in 7.00-format files, right after a name, or behind the object's name where it ends on a word | those bytes | `test_link7_pdb_name_padding`, `test_link7_pdb_objname_fill` |
| LINK 7.10 `.ILK`: each function's record holds two unset bytes between fields, a section number set for Itanium programs only and 32 bytes of an unused buffer. The code at `0x41ae41` and `0x4162f0` shows that nothing writes them on x86 | not masked. Accepted by `linkdiff.py` only at those places in a record whose fixed fields match | those bytes | `test_link7_ilk_record_leftovers` |
| LINK 7.10 `.ILK`: views placed from the top of the address space are recorded by page, in a halfword | not masked. Accepted where both halves look like such a page | a wrong page | `test_link7_ilk_view_page` |
| LINK 7.10 `.ILK`: the gap before a stored text holds one old pointer, the same in every gap | not masked. Accepted when the host's words are zero and the original's are all equal | those words | `test_link7_ilk_gaps` |
| 32-bit Microsoft linkers: three padding bytes of the MISC debug record | not masked. Sorted by `linkdiff.py` | nothing a debugger reads | `test_linker_padding_sorter` |

**The LINK 5.30 case.** LINK runs CVPACK for `/CO`. Which of the two leaves the bit unset has not been established. In the job `S14 /NOD /SEG:256 /CO` (object built without `/Zi`) the recompiled linker gave flags
0x0005 for 45 segments where the original gave 0x0007. The original run alone, with one unrelated environment variable
of 40 characters or more added, gave a file byte-identical to the recompiled one. The bit follows the size of the
environment and not the input. The interpreter gives the same bytes as the lifted code. It was a new job, not one that
had matched before. `tools/checks/example.json` runs the job set that holds it (seed 4321).

**Incremental linking** is checked by `tools/checks/relink.py`: a relink after one object changes must be incremental,
match the original's and leave an `.ILK` the original can relink from.

**Telling whether a difference is one of these:** run the original twice on the same inputs and change only something it
has no reason to read, such as the length of an unused environment variable.

## Visual C++ orders functions by address

Seen in 7.1 and 6.0 RTM; every Visual C++ spec is set up for it. For classes with virtual bases, the compiler sorts some compiler-made functions (adjustor thunks, deleting destructors and the
functions beside them) by where their records lie in memory. Every string it stores moves those records: the source and
object path, the names of its temporary files and the two spellings of each header.

* **The original does this on its own.** One source file compiled by the original in 25 folders whose names differ only in
  length gave several orders of the same functions. The code of each function was the same.
* **What was wrong in the host:** `GetLongPathNameW` was missing and `GetShortPathNameW` returned the spelling it was
  given, so one string per header was not stored. The original also used Wine's temporary folder. The spec key
  `reference_temp` now gives it the host's. In 6.0 RTM that alone put 2 of 120 objects in another order.
* **What it means for matching:** when a file's functions match but their order does not, try a build folder with the same
  path length as the original's. A PDB path or an assert string in the target often shows it.
* **What a comparison proves:** both sides run in `D:\` with the same temporary folder, so the order is compared too.

## The clock, dates and process ids

| Quirk | Handling | Could hide | Test |
|---|---|---|---|
| PE header time stamp | mask `pe-timestamp` | the four header bytes | `test_timestamps` |
| COFF object time stamp | mask `coff-timestamp` | the four header bytes | `test_coff_timestamp` |
| A `/GL` object (Visual C++ 7.1) stores the time twice | the same mask, only when both copies agree | those two fields | `test_gl_object_time` |
| Linkers, LIB, CVTRES and DUMPBIN write the run time into headers, PDBs, archive members and listings. The hosts report a fixed 1992 time (`FIXED_CLOCK`) | mask `link-clock` blanks that time and times within the hour before the original ran, in binary, decimal and `Timestamp is` form | **any** four bytes anywhere that happen to equal such a value | `test_clock_uses_the_stored_time`, `test_link_clock_forms` |
| LINK 7.10 gives each new `.PDB` a random id and copies it into the program and the `.ILK`. The host's is fixed | mask `pdb-id` blanks the 16 bytes after `RSDS` in a program and after the `.PDB`'s version, time and age | a wrong id: the host's own copies are not compared with each other | `test_pdb_id_only` |
| Visual C++ 7.1 `/Zi` gives `VC70.PDB` a random id and names it in the object. A page the file has given up can hold an older copy | the same mask, only in a type server record, or in a page with the same fields and `/names` behind it | those 16 bytes and the time beside them, and what lies behind the end of a stream in its last page | `test_pdb_id_in_objects`, `test_msf_tails` |
| Visual C++ 5 and 6 `/Zi`: the `.PDB` (format 2.00) keeps a pointer beside the size of each stream, also in older copies of its directory, and the time it was made. The rest of a stream's last page is old memory | mask `pdb2-pointers` reads the file's own directory and blanks those words and that rest only | a wrong pointer or time in those places. Sizes and page lists are compared | `test_pdb2_pointers` |
| LINK 7.10 stores the name of its temporary object, which has a random number, when a `.res` file is linked. It leaves such a file behind when `/lib /remove` fails | mask `link-temp-names`. The host uses four digits, as Windows nearly always does. With fewer the `.ILK` differs in size | those digits | `test_link_temp_names` |
| A Visual C++ precompiled header is a copy of the compiler's memory. Its pointers follow the addresses of the DLLs, so a `.PCH` made by the original cannot be used by the recompiled compiler, nor the other way round | mask `pch-image` compares the first 0x44 bytes and the size in pages. In 5.0 and 6.0 the file also holds the packed `.PDB`, whose length follows the pointers in it. `tools/checks/pch.py` compares the objects made with it | a wrong value in the file that no object shows | `test_pch_masks` |
| Objects made with a precompiled header repeat its random signature, and the byte after the object's name is never set | the same mask, in `S_OBJNAME`, `LF_PRECOMP` and `LF_ENDPRECOMP` records | a wrong signature | `test_pch_masks` |
| LINK 7.10's `.ILK` holds the program's modification time | not masked. Accepted by `linkdiff.py` at that one offset | that field | `test_link7_ilk_record_leftovers` |
| ILINK32 5.5 with `LNKDFM50.DLL` stamps the resource folders with the time as DOS packs it | mask `dos-clock`: words on a word boundary that are such a time within the hour before the run | another word that happens to be one | `test_dos_clock` |
| LIB stores each input file's modification time in the member header. BCC32 stores source dates in the object | not a mask: every input gets one fixed date (`INPUT_CLOCK`, `date_inputs` in `tools/recompile.py`) before either side runs | nothing, the date is compared | `test_inputs_are_dated_the_same_every_time` |
| RC `/v` prints temporary file names made from the process id | mask `temp-names`, console output only. CR is dropped from all console output | those names | `test_console_temp_names` |
| VC 1.5 `/Zi` writes the time as a signature into `MSVC.PDB` and the object | `unstamp` in `validate/validate.py` blanks the two places, not other copies of the same bytes | those two fields | `test_vc15_signature` |

A cached original is masked with the time it was made, not the time of the comparison.

## The reference run

| Quirk | Handling | Test |
|---|---|---|
| Wine's own `qsort` orders ties unlike Microsoft's, which changes a linker's import table | the original runs on the DLLs that were translated (`WINEDLLOVERRIDES`) | `test_translated_dlls_override_wine` |
| LINK 5.30 bound to the 286 DOS extender hangs under DOSBox | `reference_carve` gives DOSBox the program without the extender | `test_dosx16_carve` |
| LINK picks its next `.ILK` address by the machine's physical memory (at least 64 MB). On a large machine RTM and 5.0 LINK get an address that cannot be mapped and print LNK4073 | `reference_ram_mb` shows the original the 64 MB the host reports (`tools/ram64.c`) | `test_reference_sees_the_memory_the_host_reports` |
| A cached original goes stale when anything behind it changes | the key holds the job, the tool's folder, the spec, DOSBox or Wine, the way it is run and `TZ` | `test_cache_is_dropped_when_an_input_changes` |

## Things the hosts copy or allow for

| Quirk | Handling | Test |
|---|---|---|
| A 32-bit build cannot hold the 2 GB space incremental linking needs | 256 MB, with the 64 MB `.ILK` window aliased into it (`ILK_WINDOW` in `native/modules.c`, set by `cflags_for`). LINK 7.10 gets 512 MB, because its window would meet the stack in 256 MB | `test_32_bit_builds_get_the_ilk_window` |
| Windows hands out reservations on 64 KB boundaries, and `MEM_TOP_DOWN` takes the highest free place | the same (`virtual_alloc`, `take_top`). Without the first, Visual C++ 7.1 crashed on a large file | `tools/selftest_modules.py` |
| `MapViewOfFile` takes five arguments, `MapViewOfFileEx` six | the sixth is only read for the second. Reading a stray word as a chosen address stopped 7.1 | `tools/selftest_modules.py` |
| `GetLongPathNameW` and `GetShortPathNameW` give a name as it is spelled on the disk | the same. No name is shortened | `tools/selftest_modules.py` |
| The C run-time picks its heap by the Windows version | `WINDOWS` in a spec's `cflags` (XP for 7.1, NT 4.0 otherwise) | the 7.1 comparisons only |
| Programs capitalise new files | a name spelled on the command line (`/Foout.obj`, `-oout.obj`) keeps its spelling. Default names stay capitals in the DOS-era compilers | none yet: checked by hand on `msc7-r` and `bcc452-r` |
| Service-pack linkers have PE optional headers longer than the usual 0xE0 | the loader takes any size from 0xE0 | `test_long_optional_header` |
| A compiler that reads through a null pointer gets an exception, catches it and prints `INTERNAL COMPILER ERROR` (`C2` 9044 does on one valid C file with `/Od /GZ`) | the first 64 KB cannot be read or written, and such an access raises `0xC0000005` in the guest (`native/fault.c`). Before that the host read zeros and never ended. The address given for the instruction is only near it | `tools/selftest_modules.py` |
| The C run-time asks for the number, money and date settings of a locale and reads through the pointers it could not fill | `GetLocaleInfoA` and `W` answer every setting of English (United States) that Windows XP has, apart from the font signature. Before the guard on null pointers this only looked like empty text | the 6.0 linkers |
| Under Wine something sits at `0x40000000`, so LINK's first choice for its `.ILK` mapping (`0x3fff0000`) is refused and it takes `0x43ff0000`. The file records the address | `take_at` in `native/modules.c` refuses that range too | `tools/selftest_modules.py` |
| LINK 7.10 picks the step between its `.ILK` addresses by the size of the address space: 256 MB above 2 GB, as Wine reports it, and 128 MB otherwise | `LAST_ADDRESS` in the spec's `cflags`. It then maps at `0x4fff0000` and reserves 256 MB. A real 32-bit Windows gives another address in the file | `test_32_bit_builds_get_the_ilk_window` |
| LINK 7.10 drops a symbol the `.PDB` has already by comparing whole records, and their padding holds the top byte of a stack or heap address. Windows keeps both low, so that byte is mostly 0. With a high stack a relink kept 7 to 13 symbols twice | `LOW_STACK` and `HEAP` in the spec's `cflags` put both where Windows has them | `tools/checks/relink.py` on `ms-vc-link-7.1-r`: `linkdiff.py` reports the extra records |
| LINK 7.10 looks up OLEAUT32's functions by number, and only when it generates code (`/LTCG`) | `GetProcAddress` in `native/modules.c` knows the three it wants | the `/LTCG` links only |
| LINK 7.10 unmaps a grown `.ILK` and maps it again at the same address | a view at a chosen address gives its space back | `tools/selftest_modules.py` |
| LINK reserves the rest of a 64 MB block behind the `.ILK` mapping, then releases it | reservations at a chosen address are real reservations | `tools/selftest_modules.py` |
| `GetTempFileNameA` creates the file it names, and two compiles in one directory must not get the same name | `temp_file_name` in `native/modules.c` opens with `O_EXCL`, so the check and the creation are one step. Two VC 6.0 compiles in one directory can still clash elsewhere: give each its own directory | `test_names_are_taken_by_creating_them` (needs gcc) |
| DOS calls answer in ways the manuals do not give | answers recorded from DOSBox | `tools/selftest.py` with `tools/dosprobe/` |
| Building without ccache once failed on its own | the self test builds its second program that way | `tools/selftest.py` |

## The regression runner itself

| Rule | Why | Test |
|---|---|---|
| `"allow": "linkdiff"` only excuses jobs that differ in `.EXE` and `.PDB` files both sides made | `linkdiff.py` reads nothing else, so an exit code or an extra file would pass unseen | `test_padding_allowance_covers_nothing_else` |
| A changed `make` line makes a new job folder | kept jobs would otherwise stand in for the new ones | `test_changed_job_command_gets_a_new_folder` |
| A job that matched is not run again on the same program (a changed build, job, original or comparison code runs it) | hours went on repeating checks. `RERUN=1` turns it off | `test_a_pass_counts_only_for_the_same_program_and_job` |
| `tools/jobs/vc_jobs.py` makes 32-bit programs that compile | the older random C set uses 16-bit keywords, so 100 of its 130 jobs only compared error messages | none. `verify` counts jobs without an object apart |
| `verify --quick N` takes N jobs spread over the set | a smoke test while working, never the evidence for a status row | `test_quick_runs_cover_every_kind_of_job` |
| Lifted C is kept by the content of the program, the lifter and its settings, and shared between targets | a date check missed a changed program or setting | `test_lifted_code_is_dropped_when_an_input_changes` |
| Every spec in `tools/` has a row in [status.md](status.md) | a tool added without a row would look covered | `test_every_spec_has_a_row` |
| Hot code is recorded from jobs other than the ones compared | a tool counts only on inputs not used to build it | `test_example_trains_on_other_jobs` |

## Known and not handled

These have no mask and no passing test. A difference of this kind is reported.

* **VC 1.5 constant conversions out of range,** such as `(char)1e10`, emit bytes left over from a memory address, which
  the language leaves undefined. The generator in `validate/progen.py` still writes `1e10`; the 823-case result was
  reached with it replaced by `1000.0`. With `1e10` in place 61 of 180 random cases differed.
* **C/C++ 7.0 C++ debug record order** depends on a heap base that is calibrated against the original, not derived
  (`native/pass.c`). A very large program could order records differently.
* **VC6 CVPACK, `/PDB:NONE` links:** unused bytes differ (alignment bytes, the bytes after the last file name and the
  MISC debug record). `linkdiff.py` only sorts the last of these.
* **VC6 EDITBIN `/rebase`:** the output differs in the time stamp and in the checksum over it. 29 of 30 `/edit` jobs
  were identical and this was the other one.
