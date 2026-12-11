function cip_worker(stage,rt)
% Trusted file-queue bridge. Model strings are never evaluated. Only validated
% numeric ranges/bands and one of the host's fixed participant files arrive.
assert(isempty(getenv('DEEPSEEK_API_KEY')) && isempty(getenv('OPENAI_API_KEY')));
addpath(fullfile(rt,'adapter'),'-begin');
assert(strcmp(which('acycle_batch'),fullfile(rt,'adapter','acycle_batch.m')));
set(groot,'DefaultFigureVisible','off'); rng(44031,'twister');
% A complete, paid-call-free integration test, including release provenance and filtering.
smoke=fullfile(stage,'matlab-ref-test');mkdir(smoke);
x=(0:0.1:51.1)'; raw=[x,sin(2*pi*x/4)+0.35*sin(2*pi*x/1.8)+.10*randn(size(x))];
inp=fullfile(smoke,'input.csv');writematrix(raw,inp); out=fullfile(smoke,'output');
req=struct('operation','analyze','input_path',inp,'output_dir',out,'acycle_root',fullfile(rt,'upstream'), ...
 'parameters',struct('detrend','linear','evolution',false,'mtm_nw',2,'dt',.1,'nfft',1024,'filter_method','gaussian','filter_band',[.19 .31]));
jf=fullfile(smoke,'request.json');f=fopen(jf,'w');fprintf(f,'%s',jsonencode(req));fclose(f);
acycle_batch(jf,fullfile(smoke,'result.json'));
spec=readmatrix(fullfile(out,'spectrum_robust.csv'));[~,ip]=max(spec(:,2));
assert(abs(1/spec(ip,1)-4)<0.8,'CIP:PreflightSpectrum','Expected spectral peak near four input units.');
filtered=readmatrix(fullfile(out,'filtered.csv'));assert(size(filtered,1)>=500&&size(filtered,2)==3);
fid=fopen(fullfile(stage,'READY'),'w');fprintf(fid,'%s',version);fclose(fid);
for idx=1:20
    job=fullfile(stage,sprintf('Q%02d',idx));
    t0=tic;
    while ~isfile(fullfile(job,'GO'))
        if isfile(fullfile(stage,'STOP')) || toc(t0)>700, return; end
        pause(.2);
    end
    try
        acycle_batch(fullfile(job,'request.json'),fullfile(job,'matlab.json'));
        code='ok';
    catch err
        code=regexprep(err.identifier,'[^A-Za-z0-9:_-]','');
        if isempty(code), code='matlab_error'; end
    end
    fid=fopen(fullfile(job,'DONE.tmp'),'w');fprintf(fid,'%s',code);fclose(fid);
    movefile(fullfile(job,'DONE.tmp'),fullfile(job,'DONE'));
end
end
