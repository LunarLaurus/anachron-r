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

## The clock, dates and process ids

| Quirk | Handling | Could hide | Test |
|---|---|---|---|
| PE header time stamp | mask `pe-timestamp` | the four header bytes | `test_timestamps` |
| COFF object time stamp | mask `coff-timestamp` | the four header bytes | `test_coff_timestamp` |
| Linkers, LIB, CVTRES and DUMPBIN write the run time into headers, PDBs, archive members and listings. The hosts report a fixed 1992 time (`FIXED_CLOCK`) | mask `link-clock` blanks that time and times within the hour before the original ran, in binary, decimal and `Timestamp is` form | **any** four bytes anywhere that happen to equal such a value | `test_clock_uses_the_stored_time`, `test_link_clock_forms` |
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
| A 32-bit build cannot hold the 2 GB space incremental linking needs | 256 MB, with the 64 MB `.ILK` window aliased into it (`ILK_WINDOW` in `native/modules.c`, set by `cflags_for`) | `test_32_bit_builds_get_the_ilk_window` |
| Service-pack linkers have PE optional headers longer than the usual 0xE0 | the loader takes any size from 0xE0 | `test_long_optional_header` |
| Under Wine something sits at `0x40000000`, so LINK's first choice for its `.ILK` mapping (`0x3fff0000`) is refused and it takes `0x43ff0000`. The file records the address | `take_at` in `native/modules.c` refuses that range too | `tools/selftest_modules.py` |
| LINK reserves the rest of a 64 MB block behind the `.ILK` mapping, then releases it | reservations at a chosen address are real reservations | `tools/selftest_modules.py` |
| DOS calls answer in ways the manuals do not give | answers recorded from DOSBox | `tools/selftest.py` with `tools/dosprobe/` |
| Building without ccache once failed on its own | the self test builds its second program that way | `tools/selftest.py` |

## The regression runner itself

| Rule | Why | Test |
|---|---|---|
| `"allow": "linkdiff"` only excuses jobs that differ in `.EXE` and `.PDB` files both sides made | `linkdiff.py` reads nothing else, so an exit code or an extra file would pass unseen | `test_padding_allowance_covers_nothing_else` |
| A changed `make` line makes a new job folder | kept jobs would otherwise stand in for the new ones | `test_changed_job_command_gets_a_new_folder` |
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
