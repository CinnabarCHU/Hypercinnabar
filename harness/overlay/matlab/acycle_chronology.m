function result = acycle_chronology(request)
% Evaluate existing continuous, piecewise linear Acycle models without refitting.
% All coordinates in the output are metres; raw anchors remain in kyr.
p=request.parameters; out=request.output_dir;
root=fullfile(request.acycle_root,'code','seriesanalysis');
old=path; restore=onCleanup(@()path(old)); %#ok<NASGU>
addpath(root,'-begin');
assert(strcmp(which('depthtotime'),fullfile(root,'depthtotime.m')), ...
    'Chronology:Source','Missing or shadowed Acycle depthtotime.');
models=p.models; n=numel(models);
units={'km','m','dm','cm','mm','ft'}; factors=[1000,1,.1,.01,.001,.3048];
obs=zeros(n,2); valid=obs; curves=cell(n,1);
for k=1:n
    m=models(k); factor=factors(strcmp(units,m.unit));
    a=m.points; a(:,1)=a(:,1)*factor;
    assert(size(a,2)==2 && all(isfinite(a),'all') && all(diff(a)>0,'all'), ...
        'Chronology:Invalid','Expected increasing control coordinates and ages. Jumps require a segmented model.');
    curves{k}=a;
    obs(k,:)=m.observed(:)'*factor;
    valid(k,:)=m.valid(:)'*factor;
    assert(isequal(valid(k,:),a([1,end],1)') && all(ismember(obs(k,:),a(:,1))) && ...
        obs(k,2)>obs(k,1),'Chronology:Bounds','Invalid saved control bounds.');
end
controlRange=[max(obs(:,1)),min(obs(:,2))];
validRange=[max(valid(:,1)),min(valid(:,2))];
switch p.domain
    case 'section', domain=p.section_m(:)';
    case 'common_controls', domain=controlRange;
    case 'common_valid', domain=validRange;
end
lo=domain(1); hi=domain(2);
assert(lo<hi,'Chronology:Overlap','No common interval in the specified domain.');
extended=(valid(:,1)>lo | valid(:,2)<hi);
assert(~any(extended) || strcmp(p.outside,'linear_extrapolate'), ...
    'Chronology:Coverage','Outside saved range. Use a covered domain or explicitly request outside=linear_extrapolate.');
if ~isfield(p,'coordinate'), p.coordinate='increasing'; end
% Relative ages are positive distances from the requested physical endpoint.
reverse=strcmp(p.relative_to,'domain_end') || ...
    (strcmp(p.coordinate,'height_up') && strcmp(p.relative_to,'top')) || ...
    (strcmp(p.coordinate,'depth_down') && strcmp(p.relative_to,'base'));
zero=domain(1+reverse); direction=1-2*reverse;
q=[]; if isfield(p,'levels_m'), q=p.levels_m(:); end
used=q>=lo & q<=hi;
levels=q(used);
x=unique([lo;hi;levels]);
for k=1:n
    a=curves{k}; x=union(x,a(a(:,1)>=lo & a(:,1)<=hi,1));
end
% All slope changes and requested levels are exact knots on this grid.
assert(numel(x)*sum(cellfun(@(a)size(a,1),curves))<=5e7, ...
    'Chronology:Size','Select fewer runs or a smaller shared domain.');
[~,ix]=ismember(levels,x);
raw=zeros(numel(x),n); rel=raw; lineAge=raw; rate=zeros(numel(x)-1,n);
fig=figure('Visible','off','Color','w','Position',[50 50 1100 920]);
closeFig=onCleanup(@()close(fig)); %#ok<NASGU>
layout=tiledlayout(fig,3,1,'TileSpacing','compact');
ax1=nexttile(layout);hold(ax1,'on');ax2=nexttile(layout);hold(ax2,'on');
ax3=nexttile(layout);hold(ax3,'on'); colors=lines(n);
controls=cell(n,1); rows=cell(n,1); segments=cell(n,1);
for k=1:n
    m=models(k); a=curves{k};
    raw(:,k)=depthtotime(x,a);
    anchor=raw(1+reverse*(numel(x)-1),k);
    rel(:,k)=direction*(raw(:,k)-anchor);
    span=raw(end,k)-raw(1,k);
    assert(all(isfinite(raw(:,k))) && all(diff(raw(:,k))>0),'Chronology:Time','Invalid times');
    lineAge(:,k)=abs(x-zero)*span/(hi-lo);
    rate(:,k)=100*diff(x)./diff(raw(:,k));
    outside=x<obs(k,1) | x>obs(k,2);
    isControl=ismember(x,a(:,1)) & ~outside;
    delta=diff(raw(:,k));
    low=sum(delta(x(2:end)<=obs(k,1)));
    high=sum(delta(x(1:end-1)>=obs(k,2)));
    misfit=rel(:,k)-lineAge(:,k);
    [peak,imax]=max(abs(misfit));
    desc=sprintf('M%d: %g kyr',k,m.period_kyr);
    plot(ax1,x,rel(:,k),'Color',colors(k,:),'LineWidth',1.7,'DisplayName',desc);
    plot(ax1,x,lineAge(:,k),'--','Color',colors(k,:),'HandleVisibility','off');
    plot(ax1,x(isControl),rel(isControl,k),'o','Color',colors(k,:),'MarkerSize',4,'HandleVisibility','off');
    plot(ax1,x(outside),rel(outside,k),'x','Color',colors(k,:),'HandleVisibility','off');
    plot(ax2,x,misfit,'Color',colors(k,:),'LineWidth',1.5);
    stairs(ax3,x,[rate(:,k);rate(end,k)],'Color',colors(k,:),'LineWidth',1.4);
    % Keep a per-source audit trail in exports, including outside-domain controls.
    obsMask=a(:,1)>=obs(k,1) & a(:,1)<=obs(k,2);
    controls{k}=table(repmat(string(m.run_id),size(a,1),1),a(:,1),a(:,2),obsMask, ...
        'VariableNames',{'run_id','coordinate_m','raw_kyr','observed_control'});
    segments{k}=table(repmat(string(m.run_id),numel(x)-1,1),x(1:end-1),x(2:end),rate(:,k), ...
        (outside(1:end-1)|outside(2:end)), ...
        'VariableNames',{'run_id','from_m','to_m','rate_cm_kyr','extrapolated'});
    rows{k}=table(repmat(string(m.run_id),numel(x),1),x,raw(:,k),rel(:,k),lineAge(:,k), ...
        misfit,rel(:,k)-rel(:,1),outside,isControl,ismember(x,levels), ...
        'VariableNames',{'run_id','coordinate_m','raw_kyr','relative_kyr','linear_kyr', ...
        'minus_linear_kyr','minus_first_model_kyr','extrapolated','control','requested'});
    info(k)=struct('run_id',m.run_id,'age_model_sha256',m.sha256,'period_kyr',m.period_kyr, ...
        'valid_m',valid(k,:),'controls_m',obs(k,:),'control_count',sum(obsMask), ...
        'policy',m.policy,'extended_beyond_saved',extended(k),'saved_span_kyr',a(end,2)-a(1,2), ...
        'duration_kyr',span,'raw_zero_kyr',anchor,'low_extrap_kyr',low,'high_extrap_kyr',high, ...
        'extrapolated_fraction',(low+high)/span,'mean_rate_cm_kyr',100*(hi-lo)/span, ...
        'rate_range_cm_kyr',[min(rate(:,k)),max(rate(:,k))], ...
        'level_ages_kyr',rel(ix,k)','level_extrapolated',outside(ix)', ...
        'level_minus_linear_kyr',misfit(ix)','max_abs_minus_linear_kyr',peak, ...
        'max_at_m',x(imax)); %#ok<AGROW>
end
[spread,i]=max(max(rel,[],2)-min(rel,[],2));
summary=struct('domain',p.domain,'domain_m',domain,'coordinate',p.coordinate, ...
    'relative_to',p.relative_to,'zero_m',zero,'levels_m',levels','excluded_m',q(~used)', ...
    'common_controls_m',controlRange,'models',info,'max_spread_kyr',spread,'max_spread_m',x(i), ...
    'interpretation','Model differences are not errors or independent validation. No time jumps or uncertainty added.');
if n==1
    summary.duration_kyr=span;
    summary.level_ages_kyr=rel(ix,1)';
    if isfield(p,'claimed_duration_kyr')
        step=0;if isfield(p,'rounding_kyr'),step=p.rounding_kyr;end
        summary.claim_minus_model_kyr=p.claimed_duration_kyr-span;
        summary.claim_consistent=abs(summary.claim_minus_model_kyr)<=step/2+8*eps(span);
    end
else
    summary.span_range_kyr=[min([info.duration_kyr]),max([info.duration_kyr])];
    summary.level_spread_kyr=(max(rel(ix,:),[],2)-min(rel(ix,:),[],2))';
end
ylabel(ax1,'Relative time (kyr)');legend(ax1,'Location','best');
title(ax1,sprintf('Zero: %.5g m   |   solid: model   dashed: equal-span line   o: controls   x: extrapolated',zero));
ylabel(ax2,'Model - linear (kyr)');
if n>1
    plot(ax2,x,max(rel,[],2)-min(rel,[],2),'k:','LineWidth',1.5);
    title(ax2,'Departure from own baseline; dotted black = full inter-model spread');
else
    title(ax2,'Departure from equal-span linear baseline');
end
ylabel(ax3,'Rate (cm/kyr)');xlabel(ax3,'Stratigraphic coordinate (m)');
for ax=[ax1 ax2 ax3], grid(ax,'on');xlim(ax,domain);end
artifacts=struct('profile_csv',fullfile(out,'profile.csv'),'age_table_csv',fullfile(out,'age_table.csv'), ...
    'rate_csv',fullfile(out,'rates.csv'),'source_controls_csv',fullfile(out,'source_controls.csv'), ...
    'diagnostic_png',fullfile(out,'chronology.png'),'diagnostic_svg',fullfile(out,'chronology.svg'), ...
    'report_json',fullfile(out,'chronology.json'));
profile=vertcat(rows{:});
writetable(profile,artifacts.profile_csv);
writetable(profile(profile.requested | ismember(profile.coordinate_m,domain),:),artifacts.age_table_csv);
writetable(vertcat(segments{:}),artifacts.rate_csv);
writetable(vertcat(controls{:}),artifacts.source_controls_csv);
exportgraphics(fig,artifacts.diagnostic_png,'Resolution',145);
print(fig,artifacts.diagnostic_svg,'-dsvg');
provenance=struct('matlab_version',version,'interpolator','Acycle depthtotime', ...
    'depthtotime_sha256',digest(which('depthtotime')), ...
    'adapter_sha256',digest(which('acycle_chronology')), ...
    'sources',rmfield(models,'points'));
fid=fopen(artifacts.report_json,'w','n','UTF-8');
assert(fid~=-1,'Chronology:Output','Cannot write report');
writeDone=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s\n',jsonencode(struct('summary',summary,'provenance',provenance),'PrettyPrint',true));
result=struct('status','completed','backend','matlab','operation',request.operation, ...
    'summary',summary,'artifacts',artifacts,'provenance',provenance);
end

function hash=digest(file)
fid=fopen(file,'r'); done=onCleanup(@()fclose(fid)); %#ok<NASGU>
md=java.security.MessageDigest.getInstance('SHA-256');
md.update(fread(fid,inf,'*uint8'));
hash=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
