function run_wtc_demo
% Run from repository root. Only small numerical arrays leave the runner.
src=fileparts(mfilename('fullpath')); out=fullfile(pwd,'wtc-results');
if ~isfolder(out), mkdir(out); end
addpath(fullfile(pwd,'matlab'));
guard=accompat.masterPath(); %#ok<NASGU>
set(groot,'defaultFigureVisible','off');
dataDir=fullfile(pwd,'upstream','master','data');
la=load(fullfile(dataDir,'La04.mat'),'data'); la=la.data(1:2601,:);
lr=pairtext(fullfile(dataDir,'Examples','LR04stack5320ka.txt'));
map=pairtext(fullfile(src,'age_map.tsv'));
china=pairtext(fullfile(src,'china_1ka.tsv'));
age=(0:2600)'; subset=1:641;
fprintf('Rows: LR %d, ages %d, orbit %d, China %d.',size(lr,1),size(map,1),size(la,1),size(china,1));
fprintf(' Mismatches: age map %d, orbit %d, cave %d.\n',nnz(lr(1:size(map,1),1)~=map(:,1)),nnz(la(:,1)~=age),nnz(china(:,1)~=age(subset)));
assert(isequal(lr(1:size(map,1),1),map(:,1)));
assert(isequal(la(:,1),age));
assert(isequal(china(:,1),age(subset)));
obs=lr(1:size(map,1),2);
tuned=[age interp1(map(:,1),obs,age)];
fixed=[age interp1(map(:,2),obs,age)];
obliq=la(:,[1 3]); prec=la(subset,[1 4]);
checkpair(out,'china_P',china,prec,[18 24],20261212);
checkpair(out,'lr_T',tuned,obliq,[36 46],20261213);
checkpair(out,'const_T',fixed,obliq,[36 46],20261213);
checkpair(out,'china_T',china,obliq(subset,:),[36 46],20261214);
checkpair(out,'china_LR',china,tuned(subset,:),[18 24],20261215);
% Known 90 degree phase in the direction of increasing numeric age.
t=age(subset); a=[t cos(2*pi*t/20)]; b=[t sin(2*pi*t/20)];
rr=acmaster.WaveletCoherence.analyzer(struct('dat1',a,'dat2',b,'pad',1,'param',6,'dss',.1,'MonteCarloCount',0));
[~,k]=min(abs(rr.period-20)); ind=t>100 & t<540;
ph=angle(mean(rr.Wxy(k,ind)))*180/pi;
assert(abs(ph-90)<1 && median(rr.Rsq(k,ind))>.99);
writematrix([ph median(rr.Rsq(k,ind))],fullfile(out,'quadrature.csv'));
fprintf('Quadrature: %.4f degrees, median R2 %.6f\n',ph,median(rr.Rsq(k,ind)));
end

function checkpair(out,name,Xin,Yin,band,seed)
assert(isequal(Xin(:,1),Yin(:,1)) && all(isfinite([Xin Yin]),'all'));
rng(seed,'twister'); fprintf('Analyzing %s\n',name);
p=struct('dat1',Xin,'dat2',Yin,'pad',1,'dss',.1,'param',6,'MonteCarloCount',300);
r=acmaster.WaveletCoherence.analyzer(p);
a=struct('age',r.t,'period',r.period,'coi',r.coi,'R2',r.Rsq,'phase',angle(r.Wxy), ...
    'ratio95',r.wtcsig,'x',r.dat1y,'y',r.dat2y,'band',band,'seed',seed,'mc',p.MonteCarloCount);
assert(all(isfinite(a.R2),'all') && min(a.R2,[],'all')>=0 && max(a.R2,[],'all')<=1+1e-8);
valid=a.period(:)<=a.coi(:)' & a.period(:)>=band(1) & a.period(:)<=band(2);
assert(all(isfinite(a.ratio95(valid))));
a.medianR2=median(a.R2(valid)); a.coverage=mean(a.ratio95(valid)>1);
a.deltaMax=validate_upstream(Xin,Yin,r);
fprintf('%s median R2 %.5f, pointwise fraction %.5f, difference %.3g\n',name,a.medianR2,a.coverage,a.deltaMax);
save(fullfile(out,[name '.mat']),'-struct','a','-v7');
end

function err=validate_upstream(dat1,dat2,r)
% Independent entry point; fast mode only checks R2, COI and phase, never confidence.
pad=1; dss=.1; param=6; MonteCarloCount=0;
wtcML;
err=max(abs(Rsq-r.Rsq),[],'all');
assert(err<1e-10 && isequal(period,r.period) && isequal(coi,r.coi));
assert(max(abs(Wxy-r.Wxy),[],'all')<1e-10);
end

function pairs=pairtext(file)
fid=fopen(file,'rt'); assert(fid>=0); closer=onCleanup(@()fclose(fid)); %#ok<NASGU>
pairs=fscanf(fid,'%f',[2 Inf])';
assert(all(diff(pairs(:,1))>0),'Coordinates out of order: %s',file);
end
