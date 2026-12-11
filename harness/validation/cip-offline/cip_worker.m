function cip_worker(stage,rt)
% Trusted file-queue bridge. Model strings are never evaluated. Only validated
% numeric ranges/bands and one of the host's fixed participant files arrive.
assert(isempty(getenv('DEEPSEEK_API_KEY')) && isempty(getenv('OPENAI_API_KEY')));
addpath(fullfile(rt,'adapter'),'-begin');
assert(strcmp(which('acycle_batch'),fullfile(rt,'adapter','acycle_batch.m')));
set(groot,'DefaultFigureVisible','off'); rng(44031,'twister');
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
