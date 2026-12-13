function r=demoEvidence(f,d)
% Re-read data indices, not pixels. No fixed 400 ka example values.
h=d.cache;sel=getappdata(f,'PickedWTC');
r=struct('stage','result','dataset',d.dataset,'analysis_id',d.job,...
    'series_1',d.review.series_1,'series_2',d.review.series_2,'parameters',d.params,...
    'age_axis','ka BP increases towards older ages, left to right',...
    'phase_convention','arg(W1 * conj(W2)) in degrees; not a causal time delay',...
    'threshold','ratio95 = R2 / pointwise 95% AR1 threshold, not a p-value. COI valid if period <= COI.',...
    'nearby','Median R2 and fraction exceeding the pointwise 95% threshold, only COI-valid cells in ±20 kyr; cells are not independent.',...
    'selection_count',size(sel,1),'points',{{}});
if contains(d.dataset,'china')
    r.composite_note=['NOAA study 20450: the Cheng composite switches source records. ' ...
      'Near the 384 ka join, SB-14 spans 384-425 ka, SB-12 spans 425-444 ka, SB-58 spans 444-462.2 ka. ' ...
      'Check splice and chronology sensitivity before inferring a physical change.'];
end
if strcmp(d.dataset,'lr04_etp'),r=rmfield(r,'nearby');end
if contains(d.dataset,'lr04')
    r.marine_note='LR04 uses an orbitally tuned chronology. It is not independent evidence for orbital forcing.';
end
for n=1:size(sel,1)
    i=sel(n,1);j=sel(n,2);
    p=cellAt(h,i,j);
    p.id=char(64+n);
    if strcmp(d.dataset,'lr04_etp')
        % Distinguish the two selected cells from the scale nearest 100 kyr.
        [~,j100]=min(abs(log2(h.period/100)));
        p.at_100=cellAt(h,i,j100);
        p.band_80_120=near(h,i,80,120);
        p.xwt_ratio95=h.sig95(j,i);
        p.xwt_power=abs(h.Wxy(j,i))/(h.sigmax*h.sigmay);
    end
    p.series_1_value=h.dat1y(i);p.series_2_value=h.dat2y(i);
    [~,a]=min(abs(log2(h.period/23)));[~,b]=min(abs(log2(h.period/41)));
    p.at_23=cellAt(h,i,a);p.at_41=cellAt(h,i,b);
    p.band_18_24=near(h,i,18,24);p.band_36_46=near(h,i,36,46);
    r.points{n}=p;
end
end
function v=cellAt(h,i,j)
r=h.wtcsig(j,i);valid=h.period(j)<=h.coi(i);
v=struct('age_ka',h.t(i),'period_kyr',h.period(j),'R2',h.Rsq(j,i),...
    'ratio95',r,'above95',r>1,'coi_kyr',h.coi(i),'within_coi',valid,...
    'phase_deg',angle(h.Wxy(j,i))*180/pi,'near_threshold',abs(r-1)<.05);
end
function v=near(h,i,lo,hi)
p=h.period(:);u=abs(h.t(:)'-h.t(i))<=20;ok=(p>=lo & p<=hi) & (p<=h.coi(:)') & u;
v=struct('cells',nnz(ok),'median_R2',median(h.Rsq(ok)),...
    'above95_fraction',mean(h.wtcsig(ok)>1));
end
