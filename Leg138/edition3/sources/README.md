# Original distributions and page citations

**documents.csv** is the ordered register of the 100 publisher PDFs used in this edition, comprising the Scientific Prospectus (55 pages), Preliminary Report (110), Initial Reports (47 files, 1,442 pages) and Scientific Results (51 files, 935 pages). The register contains DOI and historical catalogue links where established, original titles, exact bytes, SHA-256, and number of physical pages. Preserve the original accession, PDF page and file digest with a citation. The publisher URL with `#page=N` opens physical page N. The 593 separate full-color photographic companion files have their own identities in [photos/manifest.csv](photos/manifest.csv).

The Texas A&M / Ocean Drilling Program contents snapshots are in `notices/`. They link 20 IR chapters, 47 SR contributions including a reprint, two preliminary sections, the IR policy and advisory panels, three oversized sheets, 11 core-description booklets, 11 smear-slide booklets, the index and a PDF erratum. On the IR contents, a repeated URL to a Site 793 core booklet appears between adjacent links for smear slides at Sites 850, 851 and 854. The actual Leg 138 smear-slide files are identified by their specific URLs and station numbers. The three paper foldouts contain 14 numbered works or appearances documented in [foldout_objects.csv](foldout_objects.csv).

**errata.csv** distinguishes two notices. The Chapter 1 erratum corrects the CD-ROM contents caption for Figure 7 (Site 846 evolutionary spectra). For Chapter 39 Table 2, the publisher issued a replacement ASCII table on 29 March 2000. The CD table and the later ASCII file are independent materialized distributions with their original hashes. The corrected file appears in the edition alongside its separate predecessor.

## Checking or recovering source PDFs

From the release directory, run one of the following. With a frozen source archive, no network or PDF software is needed for a checksum-verified byte recovery. The destination should be outside the research edition.

    python sources/fetch.py --dest /path/to/originals --id IR11 --id SR15 --id 846A1H
    python sources/fetch.py --dest /path/to/originals --archive-dir /path/to/four-source-zips --all-publications

Photo originals use the core ID and .pdf in the destination; original publisher filename and case remain in the registry. The four original ZIP packages are listed in `backup_archives.csv`. `backup_documents.csv` maps every physical booklet to a ZIP member and the identical publisher PDF. The live 100-document set matched the frozen archival snapshots byte-for-byte. All 5,425 registered source files across those four backups passed archive CRC, uncompressed size and SHA-256 checks. The 593 optical companion PDF files and their embedded JPEG-stream hashes were verified against their archived bytes. The live color directory listed all 593; one full-color PDF per station was also fetched directly and all eleven digests matched. These comparisons test digital reproduction and accession integrity. Claims based on a separate acquisition or autonomous analytical result are labelled at the applicable data-record level.

Publisher [Initial Reports contents](https://www-odp.tamu.edu/publications/138_IR/main.htm), [Scientific Results contents](https://www-odp.tamu.edu/publications/138_SR/main.htm) and [corrected SR39 table notice](https://www-odp.tamu.edu/publications/138_SR/index.html).
