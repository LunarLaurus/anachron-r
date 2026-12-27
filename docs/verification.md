# Verification of original media

Checked on 2026-12-25 by hash only. No file was uploaded anywhere.

- **VirusTotal**: engines flagging the file out of engines that ran, as shown on the report page. "not checked" means nobody has read that report yet: the link goes to it, and it may say the file is unknown.
- **CIRCL**: whether hashlookup (which includes the NIST NSRL set) knows the file. It is not a virus scan.
- A clean result does not prove that a file is an unaltered original.
- The flags below look like false positives. That is a judgement and not a proof.

## Coverage

- 116 distinct binaries that the recompiled tools are built from, DLLs included.
- CIRCL: all checked, 81 listed and 35 not listed.
- VirusTotal: 35 of these read and one has no report. The rest are not checked; all of the files CIRCL does not list have now been looked up.

## What is accepted without a scan, and why

This is a list of what is still open. None of it is a finding that a file is clean.

- **Binaries not read on VirusTotal**: each is listed by CIRCL, so it is a file that has been published before and that
  hashlookup knows by this hash. That says the file is not a one-off alteration. It does not say it is free of malware.
- **Downloads not scanned** (the archives and disc images at the end): CIRCL does not list them. They are accepted only as
  containers: the binaries the tools are built from are taken out of them and hashed one by one here. Anything else
  inside them has not been looked at and nothing from it is run.
- **The few detections**: at most 3 engines of about 70 on any file. Old programs of this kind are often flagged by
  single engines. They are accepted on that judgement alone.

## Read on 2026-12-26

The 19 files that CIRCL does not list, and that had no VirusTotal result, have now been looked up by report link. 18 have a report and one does not (`CVPACK.EXE` used by `link`). No file has more than 3 engines flagging it. Scores are the stored results, some of them years old: nothing was re-analysed.

| File | Program | Result |
|---|---|---|
| `C1XX3216.EXE` | `msc7-r` | [3/64 (CrowdStrike, Elastic, Malwarebytes)](https://www.virustotal.com/gui/file/25af9ec3b95b154a2defb3c5368bc96105aa165da2f1043c73143759e6094046) |
| `C23216.EXE` | `msc7-r` | [1/68 (Elastic)](https://www.virustotal.com/gui/file/0b80034a134c55b0f50666f2ef51e6b95e81778656af6d6c580f3a1568b44eba) |
| `C33216.EXE` | `msc7-r` | [1/67 (Skyhigh)](https://www.virustotal.com/gui/file/c3cb7971d19be86da357f2dd0df7f828e172c0d4cc917e3d2782ed82ff3c4697) |
| `LINK.EXE` | `ms-c-link-6.0a-r` | [0/63](https://www.virustotal.com/gui/file/163d8b86c18b93ccae9b2380d850cd42a9a5e1fd89a163b16170979afbbabb07) |
| `Q23.EXE` | `msc7-r` | [0/59](https://www.virustotal.com/gui/file/dd9ae69e00a47dec54e91cc235ce7ece2c630302655d862ae90446b6db272bc1) |
| `CVPACK.EXE` | `link` | [no report](https://www.virustotal.com/gui/file/00ef22192b3f851853236393a9799fbd6b589aecc0a08b0803a1e9cc4ffb59d1) |
| `CVPACK.EXE` | `ms-c-cvpack-6.0a-r` | [0/63](https://www.virustotal.com/gui/file/3b02810b9f864221a4a210fe70c465fb71982c832c49eb7343f2d9a14cf7f062) |
| `CVPACK.EXE` | `ms-vc-link-6.0-sp4-r` | [0/72](https://www.virustotal.com/gui/file/ef9d7a8a458f8263dd95cd30058e00c6e04293e6bca01eb1bad64941c69317b9) |
| `CVTRES.EXE` | `ms-vc-cvtres-5.0-sp3-r` | [2/72 (SecureAge, Trapmine)](https://www.virustotal.com/gui/file/16a45886f9257d990a9478c32ee6c1cbf4ac1fbcf889e5755960539233962465) |
| `IMPLIB.EXE` | `borland-implib-3.1-r` | [0/63](https://www.virustotal.com/gui/file/ef489c6a308b42937748a4032792dac3b5f0aa96f212a30e52ddfe533d55c770) |
| `IMPLIB.EXE` | `ms-c-implib-6.0a-r` | [0/63](https://www.virustotal.com/gui/file/e5eb0f2afd19e08b793991588dfcc7967fb94f0b39291389b91f8906c2806f38) |
| `IMPLIB.EXE` | `ms-c-implib-7.0-r` | [0/45](https://www.virustotal.com/gui/file/b466b2ca96add975901c2d6a51ad9246d6bf28089c7d06af8476d335385ae1bb) |
| `LIB.EXE` | `ms-c-lib-6.0a-r` | [0/63](https://www.virustotal.com/gui/file/418aec4161ef09084aaf2bed66e4de9e007eb6f2bedd1990b73707f624336ff3) |
| `LIB.EXE` | `ms-c-lib-7.0-r` | [0/57](https://www.virustotal.com/gui/file/5480c0bc26a5d996e958139fe61273a0dce7feb0420447c64aa72d413f060882) |
| `LNKDFM50.DLL` | `borland-brc32-5.5-r` | [1/70 (Cynet)](https://www.virustotal.com/gui/file/69b3bb8cc9cf31c3316ddaedd09190911bf925f20dfdbfb97add5eb8a811f97c) |
| `MSPDB60.DLL` | `ms-vc-6.0-sp4-r` | [0/68](https://www.virustotal.com/gui/file/d9f1d9b5c5a99868bc172752a98ea700bce10ddb2afdbcb5e4faeafaec3489df) |
| `RLINK32.DLL` | `borland-brc32-5.5-r` | [0/72](https://www.virustotal.com/gui/file/0ddb6d9c49ed26540fb9f4566e87493d6ce53b029dcc0ee8ce76d7fdc1a3eca1) |
| `TASMX.EXE` | `borland-tasmx-3.1-r` | [0/62](https://www.virustotal.com/gui/file/421decd9cde792c49cc35c096c93e092df98188e96fc43a58e00ee48a21b2724) |
| `TLIB.EXE` | `borland-tlib-3.02-r` | [0/55](https://www.virustotal.com/gui/file/619d266dd61294cc030b3d5e2a5765480394deee37bbc3f42d3739bd449c264c) |

CrowdStrike, Elastic, Malwarebytes, Skyhigh, SecureAge, Trapmine and Cynet each flag one or two of these old files with generic or machine-learning names. That does not prove them clean.

## Programs

### Microsoft C 6

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C1.EXE` | [0 / 63](https://www.virustotal.com/gui/file/286cee7fe1fe3770d98f198c57350a62596095e83ad6c106c1a59101490b6507) | not listed |  | `286cee7fe1fe3770d98f198c57350a62596095e83ad6c106c1a59101490b6507` |
| `C2.EXE` | [0 / 62](https://www.virustotal.com/gui/file/1b370eb86adc28e23ddca9d89c9ae627f8e280b28e63c67c4c3824004d4059d7) | not listed |  | `1b370eb86adc28e23ddca9d89c9ae627f8e280b28e63c67c4c3824004d4059d7` |
| `C3.EXE` | [0 / 63](https://www.virustotal.com/gui/file/224727d55a715057288d56c00fdd524700f1354e79b487705f1888283c079344) | not listed |  | `224727d55a715057288d56c00fdd524700f1354e79b487705f1888283c079344` |
| `CL.EXE` | [0 / 63](https://www.virustotal.com/gui/file/9f452b39def257b3e07a9f4e07857d6d8a6e36da869a30c6e20ac51ea98b9816) | not listed |  | `9f452b39def257b3e07a9f4e07857d6d8a6e36da869a30c6e20ac51ea98b9816` |
| `CVPACK.EXE` | [0/63](https://www.virustotal.com/gui/file/3b02810b9f864221a4a210fe70c465fb71982c832c49eb7343f2d9a14cf7f062) | not listed |  | `3b02810b9f864221a4a210fe70c465fb71982c832c49eb7343f2d9a14cf7f062` |
| `IMPLIB.EXE` | [0/63](https://www.virustotal.com/gui/file/e5eb0f2afd19e08b793991588dfcc7967fb94f0b39291389b91f8906c2806f38) | not listed |  | `e5eb0f2afd19e08b793991588dfcc7967fb94f0b39291389b91f8906c2806f38` |
| `LIB.EXE` | [0/63](https://www.virustotal.com/gui/file/418aec4161ef09084aaf2bed66e4de9e007eb6f2bedd1990b73707f624336ff3) | not listed |  | `418aec4161ef09084aaf2bed66e4de9e007eb6f2bedd1990b73707f624336ff3` |
| `LINK.EXE` | [0/63](https://www.virustotal.com/gui/file/163d8b86c18b93ccae9b2380d850cd42a9a5e1fd89a163b16170979afbbabb07) | not listed |  | `163d8b86c18b93ccae9b2380d850cd42a9a5e1fd89a163b16170979afbbabb07` |

### Microsoft C 7

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C13216.EXE` | [0 / 67](https://www.virustotal.com/gui/file/930c889cfe0e662295f7514e6cf6119114cfe1f834b5e8aab644ae8783ad8076) | not listed | last analysed 11 months ago | `930c889cfe0e662295f7514e6cf6119114cfe1f834b5e8aab644ae8783ad8076` |
| `C1XX3216.EXE` | [3/64 (CrowdStrike, Elastic, Malwarebytes)](https://www.virustotal.com/gui/file/25af9ec3b95b154a2defb3c5368bc96105aa165da2f1043c73143759e6094046) | not listed |  | `25af9ec3b95b154a2defb3c5368bc96105aa165da2f1043c73143759e6094046` |
| `C23216.EXE` | [1/68 (Elastic)](https://www.virustotal.com/gui/file/0b80034a134c55b0f50666f2ef51e6b95e81778656af6d6c580f3a1568b44eba) | not listed |  | `0b80034a134c55b0f50666f2ef51e6b95e81778656af6d6c580f3a1568b44eba` |
| `C33216.EXE` | [1/67 (Skyhigh)](https://www.virustotal.com/gui/file/c3cb7971d19be86da357f2dd0df7f828e172c0d4cc917e3d2782ed82ff3c4697) | not listed |  | `c3cb7971d19be86da357f2dd0df7f828e172c0d4cc917e3d2782ed82ff3c4697` |
| `CL.EXE` | [0 / 55](https://www.virustotal.com/gui/file/7bd40d45b934d33ac34ba5bd429b013b59e5b0be91e5df299c09dc416cd4619b) | not listed |  | `7bd40d45b934d33ac34ba5bd429b013b59e5b0be91e5df299c09dc416cd4619b` |
| `CVPACK.EXE` | [no report](https://www.virustotal.com/gui/file/00ef22192b3f851853236393a9799fbd6b589aecc0a08b0803a1e9cc4ffb59d1) | not listed |  | `00ef22192b3f851853236393a9799fbd6b589aecc0a08b0803a1e9cc4ffb59d1` |
| `IMPLIB.EXE` | [0/45](https://www.virustotal.com/gui/file/b466b2ca96add975901c2d6a51ad9246d6bf28089c7d06af8476d335385ae1bb) | not listed |  | `b466b2ca96add975901c2d6a51ad9246d6bf28089c7d06af8476d335385ae1bb` |
| `LIB.EXE` | [0/57](https://www.virustotal.com/gui/file/5480c0bc26a5d996e958139fe61273a0dce7feb0420447c64aa72d413f060882) | not listed |  | `5480c0bc26a5d996e958139fe61273a0dce7feb0420447c64aa72d413f060882` |
| `LINK.EXE` | [0 / 57](https://www.virustotal.com/gui/file/6ad725058d71f6538969259677ede7fbe8daa169b30134c81a929c9e15ae100a) | not listed | last analysed 11 years ago | `6ad725058d71f6538969259677ede7fbe8daa169b30134c81a929c9e15ae100a` |
| `Q23.EXE` | [0/59](https://www.virustotal.com/gui/file/dd9ae69e00a47dec54e91cc235ce7ece2c630302655d862ae90446b6db272bc1) | not listed |  | `dd9ae69e00a47dec54e91cc235ce7ece2c630302655d862ae90446b6db272bc1` |

### Visual C++ 1.5

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C13216.EXE` | [not checked](https://www.virustotal.com/gui/file/f81c6d5daff5e46acb35ba529f48f792336a116f7099ee943c5fee0dd6c4e951) | listed |  | `f81c6d5daff5e46acb35ba529f48f792336a116f7099ee943c5fee0dd6c4e951` |
| `C1XX3216.EXE` | [not checked](https://www.virustotal.com/gui/file/2e0f8330dd3410a2393aa32b379d51e97a84bbf0f389f5c045696fe0bf2b1f76) | listed |  | `2e0f8330dd3410a2393aa32b379d51e97a84bbf0f389f5c045696fe0bf2b1f76` |
| `C23216.EXE` | [not checked](https://www.virustotal.com/gui/file/2350c5189a2adcf542f3428aa2a7c0c51d8f85e5e20a186b84b6a59fc63882cf) | listed |  | `2350c5189a2adcf542f3428aa2a7c0c51d8f85e5e20a186b84b6a59fc63882cf` |
| `C33216.EXE` | [not checked](https://www.virustotal.com/gui/file/988e9f9e8b08895597b7a7abbbfe86ba379ebb5e71ade2a73e09e19b044adf94) | listed |  | `988e9f9e8b08895597b7a7abbbfe86ba379ebb5e71ade2a73e09e19b044adf94` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/e228f976c4d0c1d668e4259195ad4feca73ab87b99f26fb168f7e3fbd5992627) | listed |  | `e228f976c4d0c1d668e4259195ad4feca73ab87b99f26fb168f7e3fbd5992627` |
| `CVPACK.EXE` | [not checked](https://www.virustotal.com/gui/file/e95cf2be5acd592c092391d22c5e2dd8f23758804f1e94c358fc90bb0165aeb1) | listed |  | `e95cf2be5acd592c092391d22c5e2dd8f23758804f1e94c358fc90bb0165aeb1` |
| `IMPLIB.EXE` | [not checked](https://www.virustotal.com/gui/file/a0484e8d4abaeb2f33052f821bf4d96881e2077a6d31043ca36bfd927f7a3b78) | listed |  | `a0484e8d4abaeb2f33052f821bf4d96881e2077a6d31043ca36bfd927f7a3b78` |
| `LIB.EXE` | [not checked](https://www.virustotal.com/gui/file/dcadf5e7a21a72b9c98366ceae307dae529002f21279b0c697bdb7bdd2b0bc05) | listed |  | `dcadf5e7a21a72b9c98366ceae307dae529002f21279b0c697bdb7bdd2b0bc05` |
| `LINK.EXE` | [not checked](https://www.virustotal.com/gui/file/71c3707873a68d330670451c8beb646b369a1886ba78f1f0193890086d5e8243) | listed |  | `71c3707873a68d330670451c8beb646b369a1886ba78f1f0193890086d5e8243` |
| `Q23.EXE` | [not checked](https://www.virustotal.com/gui/file/08cce8cf3ab01061e22f7612561cd42a0e456d8b61f5bb832ba622786a9f9e8b) | listed |  | `08cce8cf3ab01061e22f7612561cd42a0e456d8b61f5bb832ba622786a9f9e8b` |
| `RC.EXE` | [not checked](https://www.virustotal.com/gui/file/838455c5ee149d3bc2adf2a80840e5ac0aae138d93ac3d8876deee16e6833ad3) | listed |  | `838455c5ee149d3bc2adf2a80840e5ac0aae138d93ac3d8876deee16e6833ad3` |

### Visual C++ 5 SP3

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C1.DLL` | [not checked](https://www.virustotal.com/gui/file/7f12a4a889c5a0277f12c391ca462657dc81ef7be769faf629331bd117983d5d) | listed |  | `7f12a4a889c5a0277f12c391ca462657dc81ef7be769faf629331bd117983d5d` |
| `C1XX.DLL` | [0 / 67](https://www.virustotal.com/gui/file/e27df3bb9a37058c85dad3fb7d1ed30b9e52d38fb6c0f66c8fdba0a11111d3d9) | not listed |  | `e27df3bb9a37058c85dad3fb7d1ed30b9e52d38fb6c0f66c8fdba0a11111d3d9` |
| `C2.EXE` | [0 / 69](https://www.virustotal.com/gui/file/e75aecaf4073b0817ffb638cae5fff636b2e2d1a090daabf8f68dbc954515fae) | not listed |  | `e75aecaf4073b0817ffb638cae5fff636b2e2d1a090daabf8f68dbc954515fae` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/bf9f9c74f756fed96e13f7f9a4273495c7dde0a1fb968e3ef6d760ad6d73dfeb) | listed |  | `bf9f9c74f756fed96e13f7f9a4273495c7dde0a1fb968e3ef6d760ad6d73dfeb` |
| `CVPACK.EXE` | [not checked](https://www.virustotal.com/gui/file/62f51b0d705d10426d5b38fc6340859d0bfc829d9d93f27d12a6caa8a2ebe6c6) | listed |  | `62f51b0d705d10426d5b38fc6340859d0bfc829d9d93f27d12a6caa8a2ebe6c6` |
| `CVTRES.EXE` | [2/72 (SecureAge, Trapmine)](https://www.virustotal.com/gui/file/16a45886f9257d990a9478c32ee6c1cbf4ac1fbcf889e5755960539233962465) | not listed |  | `16a45886f9257d990a9478c32ee6c1cbf4ac1fbcf889e5755960539233962465` |
| `IMAGEHLP.DLL` | [not checked](https://www.virustotal.com/gui/file/95e9816b2948bfbbbdd1ec1a8016e650aa3e827a7b2aac6b0ef415fcdd14719b) | listed |  | `95e9816b2948bfbbbdd1ec1a8016e650aa3e827a7b2aac6b0ef415fcdd14719b` |
| `LINK.EXE` | [0 / 72](https://www.virustotal.com/gui/file/04c892989f4cc8076ef45e033215eb7aefbdf1459cbee9b13a81f8ddb718b579) | not listed |  | `04c892989f4cc8076ef45e033215eb7aefbdf1459cbee9b13a81f8ddb718b579` |
| `MSDIS100.DLL` | [not checked](https://www.virustotal.com/gui/file/2abf240e688910b903065c2c26321d1dc3aecb82186fdbee113a01c9ef3d8943) | listed |  | `2abf240e688910b903065c2c26321d1dc3aecb82186fdbee113a01c9ef3d8943` |
| `MSPDB50.DLL` | [not checked](https://www.virustotal.com/gui/file/730497a2cc447ad0ea91c52ed9aa1b9d21572f4ca37ce686937946c5a98f7f8c) | listed |  | `730497a2cc447ad0ea91c52ed9aa1b9d21572f4ca37ce686937946c5a98f7f8c` |
| `MSVCP50.DLL` | [not checked](https://www.virustotal.com/gui/file/91cd76f9fa3b25008decb12c005c194bdf66c8d6526a954de7051bec9aae462a) | listed |  | `91cd76f9fa3b25008decb12c005c194bdf66c8d6526a954de7051bec9aae462a` |
| `MSVCRT.DLL` | [not checked](https://www.virustotal.com/gui/file/e390b0529fb9ee1214bb68302a4658b578134d92ab76bc5eb48f3badd843d210) | listed |  | `e390b0529fb9ee1214bb68302a4658b578134d92ab76bc5eb48f3badd843d210` |
| `MSVCRT.DLL` | [not checked](https://www.virustotal.com/gui/file/fb6260b07c05bdbcb6928156da514be5b6b69f095b335692ba46c561d85bd5f8) | listed |  | `fb6260b07c05bdbcb6928156da514be5b6b69f095b335692ba46c561d85bd5f8` |
| `RC.EXE` | [not checked](https://www.virustotal.com/gui/file/14a84379d318c76760bd550afaece03b5e8b39b49cbf6de7e0f7f0eac8216242) | listed |  | `14a84379d318c76760bd550afaece03b5e8b39b49cbf6de7e0f7f0eac8216242` |
| `RCDLL.DLL` | [not checked](https://www.virustotal.com/gui/file/3c36f9b3d433eb5354655796659d6247684df8158b367d334969183b35454f3c) | listed |  | `3c36f9b3d433eb5354655796659d6247684df8158b367d334969183b35454f3c` |

### Visual C++ 6

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C1.DLL` | [not checked](https://www.virustotal.com/gui/file/0792033fc3d2fec262ff95478c6a9e70a06e836ed55f0a9710200fa06c204754) | listed |  | `0792033fc3d2fec262ff95478c6a9e70a06e836ed55f0a9710200fa06c204754` |
| `C1.DLL` | [not checked](https://www.virustotal.com/gui/file/ee14a2603a1339f95db2e396751f7e51b50e421731229fb2416a01f974689d80) | listed |  | `ee14a2603a1339f95db2e396751f7e51b50e421731229fb2416a01f974689d80` |
| `C1XX.DLL` | [not checked](https://www.virustotal.com/gui/file/4095e9e8de5ac4b13dbfe310abb8de711475b1a92c5f94375919947937f3237e) | listed |  | `4095e9e8de5ac4b13dbfe310abb8de711475b1a92c5f94375919947937f3237e` |
| `C1XX.DLL` | [not checked](https://www.virustotal.com/gui/file/71718c2ba17a0e8c030ce4e29c7904661b513e3937dd701de79fc2af50a28a52) | listed |  | `71718c2ba17a0e8c030ce4e29c7904661b513e3937dd701de79fc2af50a28a52` |
| `C1XX.DLL` | [not checked](https://www.virustotal.com/gui/file/f014b3bee650224adf6cb44e51f0eeac5abbf5da666fa299d5250b2f3d1937c6) | listed |  | `f014b3bee650224adf6cb44e51f0eeac5abbf5da666fa299d5250b2f3d1937c6` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/45187b0b6288240f73272a7c61e6329c50048a76e57db3bb87b6f0229e09e27d) | listed |  | `45187b0b6288240f73272a7c61e6329c50048a76e57db3bb87b6f0229e09e27d` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/5649bd68ed833fcf4396c4a0a834e94ab1ec162316b3cbc3d8a9beabdc54e517) | listed |  | `5649bd68ed833fcf4396c4a0a834e94ab1ec162316b3cbc3d8a9beabdc54e517` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/6c8e3988a5ccd69a9f9829b5c7512848d71c018b8d24be3928d7b00b5f79f231) | listed |  | `6c8e3988a5ccd69a9f9829b5c7512848d71c018b8d24be3928d7b00b5f79f231` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/d50100ac2380d58f3f6f756961fb1319d35f5248e5fa6cafb866ca657e5dda4a) | listed |  | `d50100ac2380d58f3f6f756961fb1319d35f5248e5fa6cafb866ca657e5dda4a` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/1bf99f206271ecdbd13da2829192ea2c02e2a44c740b8d72935d5d9cb753b156) | listed |  | `1bf99f206271ecdbd13da2829192ea2c02e2a44c740b8d72935d5d9cb753b156` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/d9220fdfaf355c81f26e7b03c5dc628ec72ff81c99dc38ed98b1ad4bdbbb309c) | listed |  | `d9220fdfaf355c81f26e7b03c5dc628ec72ff81c99dc38ed98b1ad4bdbbb309c` |
| `CVPACK.EXE` | [not checked](https://www.virustotal.com/gui/file/c4377a9fd9708acdcf678957a2c35ac84d2a6d99d7f178cd5ab82f202cb29058) | listed |  | `c4377a9fd9708acdcf678957a2c35ac84d2a6d99d7f178cd5ab82f202cb29058` |
| `CVPACK.EXE` | [0/72](https://www.virustotal.com/gui/file/ef9d7a8a458f8263dd95cd30058e00c6e04293e6bca01eb1bad64941c69317b9) | not listed |  | `ef9d7a8a458f8263dd95cd30058e00c6e04293e6bca01eb1bad64941c69317b9` |
| `CVTRES.EXE` | [not checked](https://www.virustotal.com/gui/file/5e8377423582f57a94432209405fc3a96615e1799cbfab62787bed6ff40f8fe5) | listed |  | `5e8377423582f57a94432209405fc3a96615e1799cbfab62787bed6ff40f8fe5` |
| `CVTRES.EXE` | [not checked](https://www.virustotal.com/gui/file/83b602ed8e69e979fc9557f482a4a4c6c9a97b4ad67b879aedeacd2b09e5b20b) | listed |  | `83b602ed8e69e979fc9557f482a4a4c6c9a97b4ad67b879aedeacd2b09e5b20b` |
| `LINK.EXE` | [not checked](https://www.virustotal.com/gui/file/08d3a4c9701c8f6c871b2c48bd74d07422aa1f86e5d9a4ddb2c9bd6a88b857e7) | listed |  | `08d3a4c9701c8f6c871b2c48bd74d07422aa1f86e5d9a4ddb2c9bd6a88b857e7` |
| `LINK.EXE` | [not checked](https://www.virustotal.com/gui/file/9672e578fdfaa43bdb8e9c16071682988665cb90bba2904bf02f6a5576d8ffbc) | listed |  | `9672e578fdfaa43bdb8e9c16071682988665cb90bba2904bf02f6a5576d8ffbc` |
| `MSDIS110.DLL` | [not checked](https://www.virustotal.com/gui/file/965a9c55b8c0ebfa18bead612e63924f55c3ba992047dc7f256e6ca9ec0af1b9) | listed |  | `965a9c55b8c0ebfa18bead612e63924f55c3ba992047dc7f256e6ca9ec0af1b9` |
| `MSPDB60.DLL` | [not checked](https://www.virustotal.com/gui/file/7c90b80d42914562332e28c253415e72a80c6651003d08a9ffdc4ba6e27fc37c) | listed |  | `7c90b80d42914562332e28c253415e72a80c6651003d08a9ffdc4ba6e27fc37c` |
| `MSPDB60.DLL` | [0/68](https://www.virustotal.com/gui/file/d9f1d9b5c5a99868bc172752a98ea700bce10ddb2afdbcb5e4faeafaec3489df) | not listed |  | `d9f1d9b5c5a99868bc172752a98ea700bce10ddb2afdbcb5e4faeafaec3489df` |
| `MSVCP60.DLL` | [not checked](https://www.virustotal.com/gui/file/2b6b93c2d66969eb00258e2b5ad6172decebada096e3b1b077a3380c80e4a072) | listed |  | `2b6b93c2d66969eb00258e2b5ad6172decebada096e3b1b077a3380c80e4a072` |
| `RC.EXE` | [not checked](https://www.virustotal.com/gui/file/582d0e68739b1128199d0ffc12eb62f48a17a3216a791fd6be948ff9e2eb2ffa) | listed |  | `582d0e68739b1128199d0ffc12eb62f48a17a3216a791fd6be948ff9e2eb2ffa` |
| `RCDLL.DLL` | [not checked](https://www.virustotal.com/gui/file/5932342fc326b056988cebc710b414592b81c9ba18b9ae247b838a6021f2e434) | listed |  | `5932342fc326b056988cebc710b414592b81c9ba18b9ae247b838a6021f2e434` |

### Visual C++ 7.1

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C1.DLL` | [not checked](https://www.virustotal.com/gui/file/11f452af93f8e686b36b348763b33d32ae2766f1b0c360a447053bf44ec50fcc) | listed |  | `11f452af93f8e686b36b348763b33d32ae2766f1b0c360a447053bf44ec50fcc` |
| `C1XX.DLL` | [not checked](https://www.virustotal.com/gui/file/353f3d5dcd050b876e1c044b99c4bf47958d255f395a4919f406a19921be4dfa) | listed |  | `353f3d5dcd050b876e1c044b99c4bf47958d255f395a4919f406a19921be4dfa` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/bcd28f39b1798b07989c30a1df471cf87fc20e3802d130901a08f83800e6b81e) | listed |  | `bcd28f39b1798b07989c30a1df471cf87fc20e3802d130901a08f83800e6b81e` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515) | listed |  | `2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515` |
| `CVTRES.EXE` | [not checked](https://www.virustotal.com/gui/file/c08ec0a3053434a0ba017d50cf1fcd8a3bcc32cb67e43a2aefe3c01a41eedbf7) | listed |  | `c08ec0a3053434a0ba017d50cf1fcd8a3bcc32cb67e43a2aefe3c01a41eedbf7` |
| `LINK.EXE` | [not checked](https://www.virustotal.com/gui/file/0d5f9712d0da843d787bf4ce4e678abc6b737940996706b2c86101eac9df3e3c) | listed |  | `0d5f9712d0da843d787bf4ce4e678abc6b737940996706b2c86101eac9df3e3c` |
| `MSDIS140.DLL` | [not checked](https://www.virustotal.com/gui/file/7fe6e76cadff24f28557de9c904803240947691d71af59f7b71cc756287b09ba) | listed |  | `7fe6e76cadff24f28557de9c904803240947691d71af59f7b71cc756287b09ba` |
| `MSOBJ71.DLL` | [not checked](https://www.virustotal.com/gui/file/19ce191c44e783e70c762ef13c1e918fc07745c8f64fcfc7b217e73ef667c168) | listed |  | `19ce191c44e783e70c762ef13c1e918fc07745c8f64fcfc7b217e73ef667c168` |
| `MSPDB71.DLL` | [not checked](https://www.virustotal.com/gui/file/85ebd7dcbe1b9fa756f23e5f811d7dfeccdac0de14271f2c18affbf918d8cb79) | listed |  | `85ebd7dcbe1b9fa756f23e5f811d7dfeccdac0de14271f2c18affbf918d8cb79` |
| `MSVCP71.DLL` | [not checked](https://www.virustotal.com/gui/file/df96156f6a548fd6fe5672918de5ae4509d3c810a57bffd2a91de45a3ed5b23b) | listed |  | `df96156f6a548fd6fe5672918de5ae4509d3c810a57bffd2a91de45a3ed5b23b` |
| `MSVCR71.DLL` | [not checked](https://www.virustotal.com/gui/file/8094af5ee310714caebccaeee7769ffb08048503ba478b879edfef5f1a24fefe) | listed |  | `8094af5ee310714caebccaeee7769ffb08048503ba478b879edfef5f1a24fefe` |

### Visual C++ 8 (recompile in progress)

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `C1.DLL` | [not checked](https://www.virustotal.com/gui/file/be84b91b22bf67435525904e63db3c33afa6ea64dae9200e73db23439804254a) | listed |  | `be84b91b22bf67435525904e63db3c33afa6ea64dae9200e73db23439804254a` |
| `C1XX.DLL` | [not checked](https://www.virustotal.com/gui/file/e4890058a1f928538b27246af1f5c6f95551fc0ad380639b1bf1d6b143b80d09) | listed |  | `e4890058a1f928538b27246af1f5c6f95551fc0ad380639b1bf1d6b143b80d09` |
| `C2.DLL` | [not checked](https://www.virustotal.com/gui/file/ebca6ef587d6e028b50cc79fe71dd6155230ecb51014295399e8f00e8865ff86) | listed |  | `ebca6ef587d6e028b50cc79fe71dd6155230ecb51014295399e8f00e8865ff86` |
| `CL.EXE` | [not checked](https://www.virustotal.com/gui/file/3cbf4306526c06a07d09fd4785ac290c7ac7b52355944e7b377e08f5d8e7ece7) | listed |  | `3cbf4306526c06a07d09fd4785ac290c7ac7b52355944e7b377e08f5d8e7ece7` |
| `CVTRES.EXE` | [not checked](https://www.virustotal.com/gui/file/91b2e82a6bc7dff3cd1336caec81d515b7422c39a5ae19d5dc87673239f00430) | listed |  | `91b2e82a6bc7dff3cd1336caec81d515b7422c39a5ae19d5dc87673239f00430` |
| `LINK.EXE` | [not checked](https://www.virustotal.com/gui/file/3f14f86bf8e079f5c4af4ff54ffc682140eebad1ca2b911ac7f7726540d7bab4) | listed |  | `3f14f86bf8e079f5c4af4ff54ffc682140eebad1ca2b911ac7f7726540d7bab4` |
| `MSDIS150.DLL` | [not checked](https://www.virustotal.com/gui/file/546d22ab55fd613691fbd3e352b818c84b5e36e32540186f22952cc05038fefc) | listed |  | `546d22ab55fd613691fbd3e352b818c84b5e36e32540186f22952cc05038fefc` |
| `MSOBJ80.DLL` | [not checked](https://www.virustotal.com/gui/file/803d06c37d7296bf9f2a9c34eb7bebae218b5f12c18d1dd110eaaa5d323c8268) | listed |  | `803d06c37d7296bf9f2a9c34eb7bebae218b5f12c18d1dd110eaaa5d323c8268` |
| `MSPDB80.DLL` | [not checked](https://www.virustotal.com/gui/file/8db1e85503bff64aa0197c06933aa41eaa2f6dee2e223b6160d3eb463ec0f6dd) | listed |  | `8db1e85503bff64aa0197c06933aa41eaa2f6dee2e223b6160d3eb463ec0f6dd` |
| `MSVCP80.DLL` | [not checked](https://www.virustotal.com/gui/file/9fc2e85ba84cf0459aab0dc2efac734ad7b5b4c99ba19871fe8f6e35d0191838) | listed |  | `9fc2e85ba84cf0459aab0dc2efac734ad7b5b4c99ba19871fe8f6e35d0191838` |
| `MSVCR80.DLL` | [not checked](https://www.virustotal.com/gui/file/120cd25f5d6002ffd9069cf9550bc16c682bcd3323053b95146e7cd3ba2215ac) | listed |  | `120cd25f5d6002ffd9069cf9550bc16c682bcd3323053b95146e7cd3ba2215ac` |

### Borland

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `BCC.EXE` | [not checked](https://www.virustotal.com/gui/file/87c6dfbad817eeca31c069043f08063f7122663e51932ad089e6d1c563450d3b) | listed |  | `87c6dfbad817eeca31c069043f08063f7122663e51932ad089e6d1c563450d3b` |
| `BCC32.EXE` | [not checked](https://www.virustotal.com/gui/file/15342e1a2579244d839e0ed7a93f747ac3ea8721b779d105497fcae020dcadc5) | listed |  | `15342e1a2579244d839e0ed7a93f747ac3ea8721b779d105497fcae020dcadc5` |
| `BCC32.EXE` | [not checked](https://www.virustotal.com/gui/file/30740914bef525244166b5920cb404f27b3f7ef875c091f1088d8b47ac491ee5) | listed |  | `30740914bef525244166b5920cb404f27b3f7ef875c091f1088d8b47ac491ee5` |
| `BCC32.EXE` | [not checked](https://www.virustotal.com/gui/file/4363ef014e69e724116b8445d86682983d787aeb038fd2d646466633ef805f62) | listed |  | `4363ef014e69e724116b8445d86682983d787aeb038fd2d646466633ef805f62` |
| `BCC32.EXE` | [not checked](https://www.virustotal.com/gui/file/69c0ac63d34cdf9c73566d81e92189c68ca17923bd890197c8a80bdd7b6f197f) | listed |  | `69c0ac63d34cdf9c73566d81e92189c68ca17923bd890197c8a80bdd7b6f197f` |
| `BCC32.EXE` | [1 / 72](https://www.virustotal.com/gui/file/e7f7853e8c71b120839fab6505516799ec0d4bd9ae0797dcf00a1a6656ab1e5b) | not listed | Trapmine: Suspicious.low.ml.score | `e7f7853e8c71b120839fab6505516799ec0d4bd9ae0797dcf00a1a6656ab1e5b` |
| `BRC32.EXE` | [not checked](https://www.virustotal.com/gui/file/94a9dc17d47b03f6fb01cb639e25503b37761b452e7c07ec6b6c2280635f1df9) | listed |  | `94a9dc17d47b03f6fb01cb639e25503b37761b452e7c07ec6b6c2280635f1df9` |
| `BRCC32.EXE` | [not checked](https://www.virustotal.com/gui/file/8738bbf9ad1b31aa83b1662eb528cedd77f1470717ca81fea55a9e683a3d6ee7) | listed |  | `8738bbf9ad1b31aa83b1662eb528cedd77f1470717ca81fea55a9e683a3d6ee7` |
| `CPP32.EXE` | [not checked](https://www.virustotal.com/gui/file/3a964cddfa8c4d185da8ea6f7f4f5dae88ff2da1151f20b156fbc14bd3f9e184) | listed |  | `3a964cddfa8c4d185da8ea6f7f4f5dae88ff2da1151f20b156fbc14bd3f9e184` |
| `CPP32.EXE` | [0 / 72](https://www.virustotal.com/gui/file/46516ffa018290ae0064a9472efa4106fb0f96e116952c9aec8a686912679f85) | not listed | last analysed 4 years ago | `46516ffa018290ae0064a9472efa4106fb0f96e116952c9aec8a686912679f85` |
| `ILINK32.EXE` | [0 / 70](https://www.virustotal.com/gui/file/ba9f744ed5328a7e76f54f2bbf0064cae72103da157e66cf1b4751c9c1f8d5b0) | not listed |  | `ba9f744ed5328a7e76f54f2bbf0064cae72103da157e66cf1b4751c9c1f8d5b0` |
| `IMPLIB.EXE` | [not checked](https://www.virustotal.com/gui/file/afb5a152c5a59bb5b5a06f432f265e91444235b5e93ebb710e4621afd41a7d1c) | listed |  | `afb5a152c5a59bb5b5a06f432f265e91444235b5e93ebb710e4621afd41a7d1c` |
| `IMPLIB.EXE` | [0/63](https://www.virustotal.com/gui/file/ef489c6a308b42937748a4032792dac3b5f0aa96f212a30e52ddfe533d55c770) | not listed |  | `ef489c6a308b42937748a4032792dac3b5f0aa96f212a30e52ddfe533d55c770` |
| `LNKDFM50.DLL` | [1/70 (Cynet)](https://www.virustotal.com/gui/file/69b3bb8cc9cf31c3316ddaedd09190911bf925f20dfdbfb97add5eb8a811f97c) | not listed |  | `69b3bb8cc9cf31c3316ddaedd09190911bf925f20dfdbfb97add5eb8a811f97c` |
| `RLINK32.DLL` | [0/72](https://www.virustotal.com/gui/file/0ddb6d9c49ed26540fb9f4566e87493d6ce53b029dcc0ee8ce76d7fdc1a3eca1) | not listed |  | `0ddb6d9c49ed26540fb9f4566e87493d6ce53b029dcc0ee8ce76d7fdc1a3eca1` |
| `RW32CORE.DLL` | [not checked](https://www.virustotal.com/gui/file/36800c3ca4f5235494f06e637eacf7a1b68cf5727f52de738a584d98bce57842) | listed |  | `36800c3ca4f5235494f06e637eacf7a1b68cf5727f52de738a584d98bce57842` |
| `TASM.EXE` | [0 / 61](https://www.virustotal.com/gui/file/30b5dd70bb8d9770905b78ed943b19e351fc1ca685498863acb85a754156b3b5) | not listed |  | `30b5dd70bb8d9770905b78ed943b19e351fc1ca685498863acb85a754156b3b5` |
| `TASM.EXE` | [0 / 62](https://www.virustotal.com/gui/file/80534cd6a1e2c2b4376ae3f21954c6dbfa77a6998d5e0bf8b8bee6153f3174ea) | not listed |  | `80534cd6a1e2c2b4376ae3f21954c6dbfa77a6998d5e0bf8b8bee6153f3174ea` |
| `TASM32.EXE` | [1 / 69](https://www.virustotal.com/gui/file/0307e863a7769d944fd8621c6d9d8b859f72d6c2acea20bd970934d1c406203d) | not listed | Trapmine: Malicious.moderate.ml.score | `0307e863a7769d944fd8621c6d9d8b859f72d6c2acea20bd970934d1c406203d` |
| `TASMX.EXE` | [0/62](https://www.virustotal.com/gui/file/421decd9cde792c49cc35c096c93e092df98188e96fc43a58e00ee48a21b2724) | not listed |  | `421decd9cde792c49cc35c096c93e092df98188e96fc43a58e00ee48a21b2724` |
| `TLIB.EXE` | [not checked](https://www.virustotal.com/gui/file/1f6c2497fd51f98f6454c723c7ff7f2365b461fcc520ded926ba3e8987606bc9) | listed |  | `1f6c2497fd51f98f6454c723c7ff7f2365b461fcc520ded926ba3e8987606bc9` |
| `TLIB.EXE` | [0/55](https://www.virustotal.com/gui/file/619d266dd61294cc030b3d5e2a5765480394deee37bbc3f42d3739bd449c264c) | not listed |  | `619d266dd61294cc030b3d5e2a5765480394deee37bbc3f42d3739bd449c264c` |
| `TLINK.EXE` | [not checked](https://www.virustotal.com/gui/file/ab8b8b96c1bde5ff6f56c8be2c3b928d21ead7430e72b01e3b22f1fa179ad006) | listed |  | `ab8b8b96c1bde5ff6f56c8be2c3b928d21ead7430e72b01e3b22f1fa179ad006` |
| `TLINK32.EXE` | [3 / 70](https://www.virustotal.com/gui/file/476fdc04c03e9610763f6d06a8bd59904ead98fe7018b3a84d6aa6e066bfe522) | listed | Bkav Pro, Rising, TEHTRIS: generic or AI detections | `476fdc04c03e9610763f6d06a8bd59904ead98fe7018b3a84d6aa6e066bfe522` |
| `TLINK32.EXE` | [not checked](https://www.virustotal.com/gui/file/811f05efdf6e7c3b3a18f3783f1690dca56c6351b698491bac809fbbb354c616) | listed |  | `811f05efdf6e7c3b3a18f3783f1690dca56c6351b698491bac809fbbb354c616` |
| `TLINK32.EXE` | [not checked](https://www.virustotal.com/gui/file/b900a0050cc7b26cbb82604c31dd446539bfa356ce80131a2f1108e4cc0a30ab) | listed |  | `b900a0050cc7b26cbb82604c31dd446539bfa356ce80131a2f1108e4cc0a30ab` |
| `TLINK32.EXE` | [not checked](https://www.virustotal.com/gui/file/c025cec42585036fa32db9aab58f6989707fc93b5ca8a4d97e8d07393d37606b) | listed |  | `c025cec42585036fa32db9aab58f6989707fc93b5ca8a4d97e8d07393d37606b` |

## Also looked up (not build inputs)

| File | VirusTotal | CIRCL | Notes | SHA-256 |
|---|---|---|---|---|
| `cl.exe` | [0 / 70](https://www.virustotal.com/gui/file/9e45887874de83876ada2adc9943daa9094d1c1f1f9c3d93eac5ad57a1cbee2a) | not listed |  | `9e45887874de83876ada2adc9943daa9094d1c1f1f9c3d93eac5ad57a1cbee2a` |
| `c1.dll` | [0 / 70](https://www.virustotal.com/gui/file/468e39f67bc8da0d9182937ea31b11df6c9b6ebc8349ea5da9a3fc0afc006b92) | not listed |  | `468e39f67bc8da0d9182937ea31b11df6c9b6ebc8349ea5da9a3fc0afc006b92` |
| `c1xx.dll` | [0 / 71](https://www.virustotal.com/gui/file/08eb5a13d22974adb311c9f03e3c9e60a08d8e48f4ba193fa65cf157ded00640) | not listed |  | `08eb5a13d22974adb311c9f03e3c9e60a08d8e48f4ba193fa65cf157ded00640` |
| `c2.dll` | [0 / 71](https://www.virustotal.com/gui/file/d440f00231efe276cf001cf6257b4568469c72c3033eb28d5323e6ac91f19972) | not listed |  | `d440f00231efe276cf001cf6257b4568469c72c3033eb28d5323e6ac91f19972` |
| `link.exe` | [0 / 72](https://www.virustotal.com/gui/file/96544e62e8cfa222a1d045cd45cc1e053d8cf2e1a9f1c2fbca6df40ef6d309b4) | not listed |  | `96544e62e8cfa222a1d045cd45cc1e053d8cf2e1a9f1c2fbca6df40ef6d309b4` |
| `tasm4.7z` | [0 / 62](https://www.virustotal.com/gui/file/089bc5d90caae6529cd26d84b7ec3e9aa9759fbc760da63275e3a7449a4e4c3a) | not listed | the download itself | `089bc5d90caae6529cd26d84b7ec3e9aa9759fbc760da63275e3a7449a4e4c3a` |
| `TASMX.EXE` | [0 / 62](https://www.virustotal.com/gui/file/0cac03ef7365ac1309ae9999a356f5a6b91c87b6fab5435b859e081f10c4292b) | not listed |  | `0cac03ef7365ac1309ae9999a356f5a6b91c87b6fab5435b859e081f10c4292b` |

## Downloads not yet checked on VirusTotal

| File | CIRCL | SHA-256 |
|---|---|---|
| `DISKS.zip` | not listed | `dad2b4b0b464f5045f887f21e9b5993648dca25aca884a810287d972600afa30` |
| `BorlandC4SE.zip` | not listed | `14f0f02a376fc4ca609ebcdde767bcbc6b5790303e59d627a6a6c9b5a18dbf72` |
| `Borland_C++_4-5.iso` | not listed | `53419d6a7966c810e8fa8149874e683427132efdcf19cde7d9a3d1c208164a36` |
| `bcd50r1.iso` | not listed | `f73d9ab93ecdeeb5a1c53e4a60c932cea7ec53f99e1f975ef60eac576a0045dc` |
| `Borland_C++_5-02.iso` | not listed | `d0f65be7ba208aa859ad98886127710d5df8551dd845d6941b895dde5e2e8a03` |
| `hxrt.7z` | not listed | `5dfb62a79167b2cf30da80bd950bae7c18d45f4b39b8e2e32b53661a6d6d0a25` |
| `c7.zip` | not listed | `2e79b80ad3258b492f3a88cdfecfd69754d39a4bf403d9cca3299f25606d9c77` |
| `archive.7z` | not listed | `54731551c57d2b28f9f63ad65879a2ce35dc3fafc726675ed8bf2e7578de04bc` |
| `vc6pro.7z` | not listed | `4e3fa95110e263fe4a42fe151b3f5208d414db72c006beee999a76c6c0ed4261` |
| `vc6.iso` | not listed | `9c4835e22430315215396be9320fcff40a1e54ba608d16645297672809fd3956` |
| `VC.iso` | not listed | `5ae700d0285d94ec6df23828c7dc9f5634cd250363bed72e486916af22ff9545` |

## Repeating the check

`scripts/vt_check.py` hashes a set of files and repeats the CIRCL check with `--known`.
