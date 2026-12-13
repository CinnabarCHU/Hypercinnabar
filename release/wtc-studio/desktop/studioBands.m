function report=studioBands(h)
% Summarize the native log-period grid without selecting or marking any points.
bands=[18 24;36 46;80 120];
ranges=[0 2000;1000 2000;0 1000;1500 2000;1000 1500;500 1000;0 500];
p=h.period(:); age=h.t(:)';
coi=p<=h.coi(:)';
assert(isequal(size(coi),size(h.Rsq)) && isequal(size(h.sig95),size(h.Rsq)));
rows=cell(1,size(bands,1)*size(ranges,1));z=0;
for b=1:size(bands,1)
    atScale=p>=bands(b,1) & p<=bands(b,2);
    for k=1:size(ranges,1)
        lo=ranges(k,1);hi=ranges(k,2);
        atAge=age>=lo & (age<hi | (hi==2000 & age==hi));
        keep=coi & atScale & atAge;
        assert(any(keep(:)) && all(isfinite(h.Rsq(keep))) && all(isfinite(h.wtcsig(keep))));
        z=z+1;
        rows{z}=struct('age_ka',[lo hi],'period_kyr',bands(b,:),'valid_cells',nnz(keep),...
            'median_R2',median(h.Rsq(keep)),'wtc_fraction_above95',mean(h.wtcsig(keep)>1),...
            'xwt_fraction_above95',mean(h.sig95(keep)>1));
    end
end
report=struct('bands',{rows},'mask','Period <= COI only. Age bins include the lower endpoint. Only the oldest bin includes 2000 ka.',...
    'units','Fractions of equal-weight time by log-period cells, not durations. Cells are correlated. WTC and XWT use their own pointwise 95% contours.');
end
