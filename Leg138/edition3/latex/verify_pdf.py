"""Verify the finished edition against the page and placement manifests."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
import pymupdf as fitz

HERE = Path(__file__).resolve().parent


def rows(file):
    with file.open() as source:
        return list(csv.DictReader(source))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    lookup=rows(HERE/'page_map.csv')
    placements=rows(HERE/'placements.csv')
    docs=rows(HERE.parent/'sources/documents.csv')
    expected=json.loads((HERE/'preparation.json').read_text())
    unique={(r['doc_id'],int(r['pdf_page'])):r for r in lookup}
    original={(r['doc_id'],p) for r in docs for p in range(1,int(r['pages'])+1)}
    assert len(lookup)==len(unique) and unique.keys()==original
    with fitz.open(args.pdf) as pdf:
        assert len(pdf)==expected['modern_pages'],(len(pdf),expected)
        metadata=pdf.metadata
        destinations=pdf.get_toc(simple=False)
        assert len(destinations)>=len(lookup)+len(docs)
        anchors={(elm[1],elm[2]) for elm in destinations}
        roles=Counter()
        for row in lookup:
            first=int(row['modern_first']);last=int(row['modern_last'])
            assert 1<=first<=last<=len(pdf)
            title='PDF leaf '+row['pdf_page']+(' · printed '+row['printed_folio'] if row['printed_folio'] else '')
            assert (title,first) in anchors,(row['doc_id'],title,first)
            for page in range(first,last+1):
                links=pdf[page-1].get_links()
                assert any(link.get('uri')==row['source_url'] for link in links),(row,page)
            roles[row['mode']]+=1
        for p in placements:
            sheet=pdf[int(p['modern_page'])-1]
            bb=fitz.Rect(json.loads(p['modern_box']))
            assert sheet.rect.contains(bb),(p,sheet.rect)
        source_links=sum(int(r['modern_last'])-int(r['modern_first'])+1 for r in lookup)
        result={'source_documents':len(docs),'source_pages_with_matching_unique_link_and_outline':len(unique),
                'all_mapped_edition_pages_with_working_source_link':source_links,
                'edition_pages':len(pdf),'outline_entries':len(destinations),'geometry_checked_placements':len(placements),
                'leaf_roles':dict(roles),'title':metadata['title'],'producer':metadata['producer']}
    if args.out:args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    main()
