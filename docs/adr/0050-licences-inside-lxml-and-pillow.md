---
title: "Licences inside the lxml and Pillow wheels"
type: adr
status: planned
owner: R1
updated: 2026-12-27
covers: []
tags: [4ce, adr]
number: 50
decision_status: accepted
superseded_by: null
---

# ADR-0050: Licences inside the lxml and Pillow wheels

## Context

Reading [Office files](../architecture/knowledge.md#office-files) brings lxml, which python-docx and python-pptx need, and Pillow, which python-pptx needs. The [licence gate](../architecture/licences.md) reads a package's own metadata (lxml: BSD-3-Clause; Pillow: MIT-CMU, approved by [ADR-0049](0049-ingest-and-malware-scanning.md) point 12), not what its binary wheels carry inside.

- lxml's `LICENSES.txt` says its binary wheels include zlib, iconv, libxml2, libxslt and libexslt, iconv under LGPL-2.1. In the Windows and Linux x86-64 wheels GNU libiconv is linked into lxml's own modules. The policy allows LGPL only unmodified, as a separate process or a dynamic link, and only after an ADR; a static link is neither.
- Pillow's wheels carry other libraries, several under licences the policy doesn't name.

## Decision

Taken on the owner's go-ahead of 2026-12-27. It covers lxml 6.2.1 and Pillow 13.0.0, the locked versions, as read below. A new version needs a new review.

1. **An exception for GNU libiconv in lxml 6.2.1's wheels:** LGPL-2.1, statically linked. It is allowed only unmodified, exactly as PyPI ships it: 4CE does not rebuild or repackage lxml. Three things ship with the program: the LGPL-2.1 text ([`deploy/licences/lgpl-2.1.txt`](../../deploy/licences/lgpl-2.1.txt)), a credit notice, and where the source is (both in [`core/knowledge/NOTICE`](../../core/knowledge/NOTICE)): lxml's sdist and the GNU libiconv release it names. Its build settings name 1.18 for the Linux wheels and 1.19 for the Windows wheels, and the installed Windows wheel reports 1.19.
2. **What Pillow 13.0.0's wheels carry is approved,** each library under the licence the wheel's licence file gives it (the table below).
3. **[`tools/licence-review.toml`](../../tools/licence-review.toml) records each package's whole expression** for that version, with an `[[approved]]` entry naming this record for exactly it.

| Library in Pillow | Licence (SPDX) | Named by the licence file of the wheel for |
| --- | --- | --- |
| FreeType 2.14.3 | FTL (offered as FTL or GPL-2.0; the FreeType License is taken) | Windows, Linux |
| HarfBuzz 14.5.0 | LicenseRef-HarfBuzz-Old-MIT | Windows, Linux |
| libjpeg-turbo 3.2.0 | IJG AND BSD-3-Clause AND Zlib | Windows, Linux |
| libpng 1.6.58 | libpng-2.0 | Windows, Linux |
| libtiff 4.7.2 | libtiff; for its LZW code LicenseRef-Berkeley-LZW, which only the Windows file names | Windows, Linux |
| libwebp 1.6.0 (with libsharpyuv), libyuv | BSD-3-Clause | Windows, Linux |
| libavif 1.4.2, dav1d, OpenJPEG 2.5.4 | BSD-2-Clause | Windows, Linux (the Windows file names dav1d for libavif's `src/obu.c`) |
| brotli 1.2.0, Little CMS 2.19.1 | MIT | Windows, Linux |
| liblzma (XZ 5.8.4) | 0BSD (the Linux file: public domain) | Windows, Linux |
| zlib-ng 2.3.3 on Windows, zlib in the Linux file | Zlib | Windows, Linux |
| libaom, libraqm 0.11.0 | BSD-2-Clause, MIT | Linux only, though both are compiled into the Windows wheel too |
| bzip2 | bzip2-1.0.6 | Linux |
| Tcl/Tk headers | TCL | Linux |
| libxcb 1.17.0 | X11 | Linux |
| libXau, libXdmcp | MIT-open-group | Linux |
| Zstandard | BSD-3-Clause | Linux |

Pillow itself is MIT-CMU. The wheels' SBOM also lists pythoncapi-compat (0BSD, a header) and Pillow's own FriBiDi shim (MIT-CMU). Neither wheel carries FriBiDi (LGPL-2.1-or-later), which is loaded from the system if it is there, or libimagequant (GPL-3.0-or-later), which isn't built in: neither is approved. The LGPL and GPL parts of XZ Utils are tools and scripts, not liblzma. libavif's licence file also names files of its source that are not in the library (Gradle scripts under Apache-2.0, iccjpeg, gdk-pixbuf). The credits are in [`core/knowledge/NOTICE`](../../core/knowledge/NOTICE); the licence texts ship inside the package, but for [libaom](../../deploy/licences/aom.txt)'s and [libraqm](../../deploy/licences/raqm.txt)'s, which the Windows wheel leaves out.

### What was read

On 2026-12-27:

- **The Windows x86-64 wheels for CPython 3.12:** Pillow's `dist-info/licenses/LICENSE` and `sboms/pillow-13.0.0.cdx.json`, lxml's `dist-info/licenses/LICENSE.txt` and `LICENSES.txt`, and their compiled modules, for what is in them.
- **The Linux x86-64 (manylinux) wheels for CPython 3.12:** the same.
- **lxml's sdist** (sha256 `6cb01e7459e7a99d0e446ef323ec4e2c50549407d606756d1ed5f3e0dc82b8c6`): `pyproject.toml`, `buildlibxml.py` and `CHANGES.txt`.

The wheels for macOS, ARM, musl and other Python versions were not read: shipping 4CE with one needs it read first.

## Alternatives considered

| Option | Why not |
| --- | --- |
| Read `.docx` and `.pptx` with the standard library's zip and XML modules | It drops lxml, but 4CE would write and keep those readers itself; the owner chose to approve both |
| Leave Pillow approved as MIT-CMU alone | The libraries in its wheels would ship unapproved |

## Consequences

- **The gate holds Pillow's version but not lxml's.** A new Pillow fails it until it is read; a new lxml passes on its own metadata, so whoever updates it has to read it.
- **Whatever packages the program must carry** `core/knowledge/NOTICE` and `deploy/licences/`. Nothing checks that yet.
- **For the legal review** ([ADR-0023](0023-third-party-services.md) point 5): LGPL-2.1 section 6 also asks that the program's terms let a customer modify it for their own use and reverse engineer it to debug that, and it lists the ways of offering the library's source; naming where it is may not be enough.
- **Unverified:** the Windows wheels take libiconv prebuilt from lxml's Windows library builds, which were not read, so whether those change it is unknown.
- **Not covered:** lxml's `isoschematron` stylesheets, two of which its `LICENSES.txt` calls unlicensed. 4CE does not import `lxml.isoschematron`. Left for R4.

## Status

Accepted on 2026-12-27, on the owner's go-ahead of that day.
