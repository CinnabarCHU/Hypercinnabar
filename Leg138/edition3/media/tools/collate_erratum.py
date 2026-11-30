"""Report exact SR39 Table 2 edition associations, leaving each published value intact."""
import csv
import gzip
from collections import defaultdict
from build_media import HOME, readcsv, writecsv


def main():
    ds={r['dataset_id']:r for r in readcsv(HOME/'datasets.csv')}
    def rows(edition):
        p=HOME.parent/ds['SR.C39.TABLE2.'+edition]['data_path']
        with gzip.open(p,'rt',encoding='utf8') as file:return list(csv.DictReader(file,delimiter='\t'))
    cd=rows('CD');later=rows('CORRECTED');out=[]
    names=['depth_mbsf','depth_offset_m','depth_mcd','age_ma','d18o','d13c']
    def identity(x):return (''.join(x['sample'].split()).lower(),''.join(x['laboratory_id'].split()))
    for x in cd:
        k=identity(x)
        matches=[y for y in later if identity(y)==k]
        method='sample and laboratory ID; ignore whitespace and sample-letter case'
        if not matches and (x['sample'],x['laboratory_id'])==('844B-26X-6, 0-150','S93/ 790'):
            matches=[y for y in later if y['sample']=='844B-26X-6,0-150' and y['laboratory_id']=='S93/@790']
            method='editorial comparison of literal ID variant; same sample and six numeric tokens, laboratory key differs'
        if len(matches)!=1:raise ValueError(x)
        y=matches[0]
        out.append(dict(CD_line=x['source_line'],corrected_line=y['source_line'],CD_sample=x['sample'],corrected_sample=y['sample'],CD_lab=x['laboratory_id'],corrected_lab=y['laboratory_id'],method=method,all_six_numeric_tokens_identical=all(x[n]==y[n] for n in names)))
    if len(set(x['corrected_line'] for x in out))!=197 or not all(x['all_six_numeric_tokens_identical'] for x in out):raise ValueError('Source edition collation changed')
    writecsv(HOME/'evidence/sr/ch39_version_comparison.csv',out)


if __name__=='__main__':main()
