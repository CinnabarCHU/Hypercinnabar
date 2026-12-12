function main = start_acycle
% Dedicated desktop. This listener accepts only local WTC requests, never MATLAB expressions.
root=fileparts(mfilename('fullpath'));
state=fullfile(root,'state');
cfg=jsondecode(fileread(fullfile(state,'settings.json')));
assert(strcmp(root,cfg.root),'The demo moved. Reinstall it in its new folder.');
cd(root); % Avoid a checkout or another installation shadowing the packaged entry points.
addpath(fullfile(root,'runtime','acycle')); setup_acycle;
addpath(fullfile(root,'desktop'));
setenv('ACYCLE_LOG_DIR',fullfile(state,'journals'));
set(groot,'DefaultFigureVisible','on');
main=ac(cfg.workspace);
set(main,'Visible','on'); figure(main); drawnow;
folder=tempname(state);mkdir(folder);
ticker=timer('ExecutionMode','fixedSpacing','Period',.25,'BusyMode','drop',...
    'TimerFcn',@(~,~)poll(main,cfg,folder));
listener=addlistener(main,'ObjectBeingDestroyed',@(~,~)dispose(ticker,folder));
setappdata(main,'DemoLink',struct('timer',ticker,'listener',listener));
start(ticker);
writeJSON(fullfile(state,'desktop.json'),struct('folder',folder,'pid',feature('getpid')));
disp('Acycle WTC Demo ready.');
end

function poll(main,cfg,folder)
if ~isgraphics(main)||isappdata(main,'WTCBusy'),return;end
items=dir(fullfile(folder,'*.request'));
if isempty(items),return;end
for f=reshape(items,1,[])
    runid=regexp(f.name,'^([0-9]{8}T[0-9]{6}Z-[0-9a-f]{12})\.request$','tokens','once');
    if isempty(runid),continue;end
    prefix=fullfile(folder,runid{1});
    if ~movefile([prefix '.request'],[prefix '.busy']),continue;end
    try
        q=jsondecode(fileread([prefix '.busy']));
        assert(posixtime(datetime('now','TimeZone','UTC'))<q.deadline,'Demo request expired.');
        out=fullfile(cfg.workspace,'.acycle','runs',runid{1},'outputs');
        assert(isfolder(out),'Output directory unavailable.');
        if startsWith(q.options.action,'movie_')
            r=movieControl(main,cfg,q.options);
        else
            r=demoRun(main,cfg.workspace,q.options,out);
        end
        if strcmp(q.options.action,'refresh') && ~isappdata(main,'ActiveWTC') && ~isappdata(main,'PendingWTC')
            figure(main);drawnow;
        elseif strcmp(q.options.action,'run') && isappdata(main,'PendingWTC')
            pending=getappdata(main,'PendingWTC');
            if isgraphics(pending.ui),figure(pending.ui);drawnow;end
        end
        r.ok=true;
    catch err
        r=struct('ok',false,'message',err.message,'identifier',err.identifier);
        fprintf(2,'WTC: %s\n',getReport(err,'extended','hyperlinks','off'));
    end
    if isfolder(folder)
        writeJSON([prefix '.reply'],r);
        delete([prefix '.busy']);
    end
end
end

function writeJSON(path,v)
file=[path '.tmp'];fid=fopen(file,'w','n','UTF-8');assert(fid>=0);
fprintf(fid,'%s',jsonencode(v));fclose(fid);movefile(file,path,'f');
end

function dispose(clock,folder)
if isvalid(clock),stop(clock);delete(clock);end
if isfolder(folder),rmdir(folder,'s');end
end
