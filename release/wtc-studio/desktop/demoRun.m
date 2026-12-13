function result=demoRun(main,workspace,q,out)
% The assigned Acycle desktop owns the UI, the cached coefficients and the export.
assert(~isappdata(main,'WTCBusy'),'An Acycle operation is in progress.');
setappdata(main,'WTCBusy',true);
unlock=onCleanup(@()releaseLock(main)); %#ok<NASGU>
guard=accompat.masterPath(); %#ok<NASGU>
before=findall(groot,'Type','figure');
restore=onCleanup(@()acgui.scopeMaster(before)); %#ok<NASGU>
if strcmp(q.action,'refresh')
    ctx=acgui.state(main);
    if ~isfield(ctx,'val1'),ctx.val1=1;end
    acgui.refresh(ctx,workspace);drawnow;
    listing=cellstr(ctx.listbox_acmain.String);
    result=struct('refreshed',true,'folder',ctx.edit_acfigmain_dir.String,...
        'etp_visible',any(contains(listing,'Example-La2004-1E.5T-1P-0-2000.txt')),...
        'native_visible',any(contains(listing,'LR04_0_2000ka.txt')),...
        'matched_visible',any(contains(listing,'LR04_0_2000ka_4kyr.txt')) && ...
            any(contains(listing,'La2004_ETP_0_2000ka_4kyr.txt')),...
        'resampled_visible',any(contains(listing,{'_1kyr.txt','_4kyr.txt'})),...
        'count',numel(listing),'china_visible',any(contains(listing,'Cheng2016.txt')),...
        'prepared_visible',any(contains(listing,'Cheng2016-mean_0_640-bin1.txt')),...
        'lr_visible',any(contains(listing,'LR04stack5320ka_0_640-rsp1.txt')));
    return
end
isRun=strcmp(q.action,'run');
waiting=getappdata(main,'PendingWTC');
if isRun
    assert(isempty(waiting)||~isgraphics(waiting.ui),'A parameter review is open. Inspect it or close the old window first.');
    if strcmp(q.dataset,'lr04_etp')
        seed=20261216;
    elseif strcmp(q.dataset,'lr04')
        seed=20261213;
    elseif strcmp(q.dataset,'china')
        seed=20261212;
    elseif strcmp(q.dataset,'china_lr04')
        seed=20261215;
    else
        error('Unknown WTC demo.');
    end
    names=q.files;
    assert(iscell(names)&&numel(names)==2);
    for k=1:2
        [parent,~,ext]=fileparts(names{k});
        assert(isempty(parent)&&strcmp(ext,'.txt'),'Invalid data file');
    end
    a=fullfile(workspace,names{1});b=fullfile(workspace,names{2});
    ctx=acgui.state(main);
    if strcmp(q.dataset,'lr04_etp')
        checkData(q,workspace);
        left=load(a); right=load(b);
        assert(isequal(left(:,1),right(:,1)) && (isequal(left(:,1),(0:4:2000)') || ...
            isequal(left(:,1),(0:2000)')),'Expected the confirmed uniform sample grid.');
    end
    ctx.data_name=char(a,b);ctx.unit='kyr';ctx.unit_type=2;
    ctx.MonZoom=1;ctx.main_unit_selection=0;ctx.lang_choice=0;
    base=fileparts(fileparts(mfilename('fullpath')));
    labels=readtable(fullfile(base,'runtime','acycle','upstream','master','code','bin','langdict.xlsx'),'VariableNamingRule','preserve');
    ctx.lang_id=labels.ID;
    ctx.lang_var=table2cell(labels(:,2));
    if ~isfield(ctx,'sortdata'),ctx.sortdata=0;end
    if ~isfield(ctx,'val1'),ctx.val1=1;end
    if ~isfield(ctx,'path_temp'),ctx.path_temp=tempdir;end
    ctx.demoOptions=q;
    ui=demoWaveletGUI(ctx);
    waiting=struct('ui',ui,'q',q,'seed',seed,'window',ui.Number,'out',out);
    setappdata(main,'PendingWTC',waiting);
    if q.review
        h=acgui.state(ui);
        set(h.pushbutton2,'Enable','on','Callback',@(src,evt)manualRun(main,workspace,ui,q.request_id));
        studioFloat(main,false);
        set(ui,'CloseRequestFcn',@(src,evt)cancelReview(main,ui,out),'Visible','on');
        studioFloat(ui,true);
        drawnow
    end
end
if isRun || any(strcmp(q.action,{'inspect','execute'}))
    assert(~isempty(waiting)&&isgraphics(waiting.ui),'Review window closed. Ask to open parameters again.');
    assert(strcmp(waiting.q.owner,q.owner),'Review belongs to another session.');
    if isfield(q,'review_id'),assert(strcmp(q.review_id,waiting.q.request_id),'Stale review.');end
    ui=waiting.ui; h=acgui.state(ui);
    if ~isRun
        % The edit lost focus when the user switched to chat or clicked Run.
        % Pump pending edits without focusing a uicontrol or raising its parent.
        drawnow;pause(.06);drawnow;
        assert(isgraphics(ui),'Review was closed.');
    end
    [r,p]=summary(ui,h,waiting);
    r.review_id=waiting.q.request_id;
    if (isRun && q.review) || strcmp(q.action,'inspect')
        result=r;return
    end
    assert(isempty(r.validation_error),r.validation_error);
    opts=waiting.q;
    checkData(opts,workspace);
    out=waiting.out;
    if ~isRun && isfield(q,'show_result'),opts.show_result=q.show_result;end
    beforeRun=r; beforeRun.stage='executed';
    beforeRun.executed_by='harness';
    if isfield(q,'from_button')&&q.from_button,beforeRun.executed_by='user';end
    oldrng=rng;reset=onCleanup(@()rng(oldrng)); %#ok<NASGU>
    rng(waiting.seed,'twister');
    controls=findall(ui,'Enable','on','Type','uicontrol');
    set(controls,'Enable','inactive');
    originalClose=ui.CloseRequestFcn;
    set(ui,'CloseRequestFcn',@(src,evt)disp('WTC in progress.'));
    set(h.pushbutton2,'String','Running...');
    drawnow
    if isappdata(ui,'LiveRunPressed'),pause(.55);drawnow;end
    try
        if strcmp(beforeRun.executed_by,'user')
            activity(ui,out,waiting.q.request_id,'user_started','');
        end
        studioFloat(ui,false);
        % Keep the actual controls available to demoRead, off screen.
        if strcmp(beforeRun.executed_by,'harness')
            set(ui,'Visible','off');
            drawnow;
        end
        h=compute(h);
        h.edit1=struct('String',r.series_1);h.edit2=struct('String',r.series_2);
        h=demoRedraw(h,p);
        data=struct('cache',h,'params',p,'review',beforeRun,'dataset',opts.dataset,...
            'window',waiting.window,'owner',q.owner,'visible',opts.show_result,'job',opts.request_id);
        attach(data);
        studioFloat(h.figwave,true);
        result=saveLive(data,out);
    catch err
        if isgraphics(ui)
            set(ui,'CloseRequestFcn',originalClose,'Visible','on');
            set(h.pushbutton2,'String','Run by myself');
            set(controls(isgraphics(controls)),'Enable','on');
        end
        rethrow(err)
    end
    if strcmp(beforeRun.executed_by,'user')
        result.event='user_completed';
    end
    delete(ui);rmappdata(main,'PendingWTC');
    result.form_closed=~isgraphics(ui);
    setappdata(main,'ActiveWTC',data);
    if strcmp(opts.dataset,'lr04_etp')
        setappdata(main,'WTCOriginalMatrix',data.cache.Rsq);
        setappdata(main,'XWTOriginalMatrix',data.cache.Wxy);
    end
    if opts.review
        if strcmp(beforeRun.executed_by,'user')
            result.workspace_display=publishManual(main,workspace,data,out);
        end
        signalReview(out,result);
    end
    return
end
data=getappdata(main,'ActiveWTC');
assert(~isempty(data)&&isgraphics(data.cache.figwave),'No live WTC result. Run analysis first.');
assert(strcmp(data.owner,q.owner),'The current result belongs to another session.');
assert(isempty(waiting)||~isgraphics(waiting.ui),'Finish the pending review before using the last plot.');
fig=data.cache.figwave;
if strcmp(q.action,'restyle')
    liveTip(fig,'hide');
    p=data.params;
    keys={'palette','arrows','min_period','max_period','coi','significance','phase_threshold','full_phase'};
    for k=1:numel(keys)
        key=keys{k};if isfield(q,key),p.(key)=q.(key);end
    end
    assert(p.min_period<p.max_period,'Min period must be less than max period.');
    data.params=p;
    originalPicks=getappdata(fig,'PickedWTC');
    if isfield(q,'keep_first') && q.keep_first
        assert(isequal(size(originalPicks),[2 2]),'Expected A and B before removing B.');
        originalPicks=originalPicks(1,:);
    end
    data.cache=demoRedraw(data.cache,p);
    setappdata(data.cache.figwave,'PickedWTC',originalPicks);
    attach(data);
elseif strcmp(q.action,'points')||strcmp(q.action,'clear_points')
    if strcmp(q.action,'clear_points'),demoPick(fig,'clear');end
    result=demoEvidence(fig,data);
    if ~isfield(q,'include_plot') || ~q.include_plot,return;end
elseif ~strcmp(q.action,'export')
    error('Unknown WTC action.');
end
if isfield(q,'show_result'),data.visible=q.show_result;end
result=saveLive(data,out);
setappdata(main,'ActiveWTC',data);
end

function handles=compute(handles)
handles.wavehastorerun=1;
demoRead;
end

function checkData(q,ws)
for k=1:2
    path=fullfile(ws,q.files{k});
    f=fopen(path,'rb');assert(f>=0,'Missing input. Reopen the parameter review.');
    bytes=fread(f,inf,'*uint8');fclose(f);
    md=java.security.MessageDigest.getInstance('SHA-256');
    hash=lower(reshape(dec2hex(typecast(md.digest(typecast(bytes,'int8')),'uint8'),2).',1,[]));
    assert(strcmp(hash,q.hashes{k}),'Data changed since review. Close this form and check your input again.');
end
end
function [r,p]=summary(ui,h,w)
p=demoParams(h); a=getappdata(ui,'AcycleDefaults'); b=getappdata(ui,'Proposal');
message='';
if ~(isfinite(p.min_period)&&isfinite(p.max_period)&&p.min_period>=2&&p.min_period<p.max_period&&p.max_period<=512)
    message='Period range must increase within 2–512 kyr.';
elseif ~(p.monte_carlo>=30&&p.monte_carlo<=2000&&p.monte_carlo==round(p.monte_carlo))
    message='MC pairs must be an integer from 30 to 2000.';
elseif ~(p.phase_threshold>=0&&p.phase_threshold<=1)
    message='Phase threshold must be between 0 and 1.';
elseif ~(p.scale_step>=.05&&p.scale_step<=.2)
    message='Scale step must be between 0.05 and 0.2 octaves.';
end
r=struct('stage','awaiting_review','computed',false,'dataset',w.q.dataset,'window',w.window,...
'series_1',h.edit1.String,'series_2',h.edit2.String,'defaults',a,'proposed',b,'current',p,...
'agent_changes',changes(a,b),'human_changes',changes(b,p),'validation_error',message);
r.run_options=struct('button',get(h.pushbutton2,'String'),...
    'button_enabled',strcmp(h.pushbutton2.Enable,'on') && ~isempty(h.pushbutton2.Callback),...
    'chat_execution',true,'read_existing_result',true);
r.editable={'min_period','max_period','monte_carlo','scale_step','phase_threshold',...
    'arrows','palette','padding','plot_series','coi','significance'};
end

function v=changes(a,b)
v=struct();names=fieldnames(a);
for k=1:numel(names)
    key=names{k};
    if ~isequaln(a.(key),b.(key)),v.(key)=struct('from',a.(key),'to',b.(key));end
end
end

function attach(d)
f=d.cache.figwave;
setappdata(f,'LiveTipSource',d);
if ~isappdata(f,'PickedWTC'),setappdata(f,'PickedWTC',zeros(0,2));end
setappdata(f,'WTCage',d.cache.t(:));setappdata(f,'WTCperiod',d.cache.period(:));
set(f,'WindowButtonDownFcn',@(fig,evt)demoPick(fig,'mouse'),...
    'Name','Acycle  |  LR04 × La04 ETP    ·    0–2 Ma',...
    'NumberTitle','off','PaperPositionMode','auto','InvertHardcopy','off');
demoPick(f,'paint');
end
function result=saveLive(d,out)
h=d.cache;wtc=h.figwave;
liveTip(wtc,'hide');
if d.visible
    % Export requests during a chat turn must not take focus from the editor.
    set(wtc,'Visible','on');
else
    set(wtc,'Visible','off');
end
drawnow;
R2=h.Rsq;age=h.t;coi=h.coi;period=h.period;
ratio95=h.wtcsig;phase=angle(h.Wxy);
if any(strcmp(d.dataset,{'lr04','lr04_etp'})),band=[36 46];else,band=[18 24];end
ok=period(:)>=band(1) & period(:)<=band(2) & period(:)<=coi(:)';
assert(any(ok,'all')&&all(isfinite(R2(ok))),'No valid WTC cells.');
result=demoEvidence(wtc,d);
result.review=d.review;result.review.computed=true;result.form_closed=true;
result.executed_by=d.review.executed_by;
result.median_R2=median(R2(ok));result.coverage95=mean(ratio95(ok)>1);
result.band_kyr=band;result.n=numel(age);
result.window=d.window;result.figure=wtc.Number;result.visible=strcmp(wtc.Visible,'on');
result.arrows=d.params.arrows;result.min_period=d.params.min_period;result.max_period=d.params.max_period;
first=d.review.series_1;second=d.review.series_2;parameters=d.params;points=result.points;
verifyPeriodWindow(wtc,d.params);
print(wtc,fullfile(out,'WTC.svg'),'-dsvg','-painters');
writeStudioPreview(wtc,fullfile(out,'WTC.png'),d.params);
verifyPeriodWindow(wtc,d.params);
if strcmp(d.dataset,'lr04_etp')
    assert(isequal(age(:),(0:h.dt:2000)') && ismember(h.dt,[1 4]));
    result.step_kyr=h.dt;
    if isfield(d.params,'full_phase') && d.params.full_phase
        assert(~d.params.significance && d.params.arrows && d.params.phase_threshold==0 && d.params.coi);
        result.display_checks=struct('xwt',getappdata(findall(wtc,'Tag','AcycleXWTGrid'),'PhaseSamples'),...
            'wtc',getappdata(findall(wtc,'Tag','AcycleWTCGrid'),'PhaseSamples'));
    end
    result.spectral_summary=studioBands(h);
    xwt_power=abs(h.Wxy/(h.sigmax*h.sigmay));xwt_ratio95=h.sig95;
    lr04=h.dat1y;etp=h.dat2y;
end
save(fullfile(out,'WTC.mat'),'R2','age','period','phase','coi','ratio95','band','first','second','parameters','points','-v7');
if strcmp(d.dataset,'lr04_etp')
    save(fullfile(out,'WTC.mat'),'lr04','etp','xwt_power','xwt_ratio95','-append');
end
end

function releaseLock(main)
if isgraphics(main)&&isappdata(main,'WTCBusy'),rmappdata(main,'WTCBusy');end
end

function manualRun(main,workspace,ui,id)
if ~isgraphics(main)||~isgraphics(ui)||isappdata(main,'WTCBusy'),return;end
w=getappdata(main,'PendingWTC');
if isempty(w)||~isequal(w.ui,ui)||~strcmp(id,w.q.request_id),return;end
q=struct('owner',w.q.owner,'review_id',id,'action','execute','show_result',true,'from_button',true);
try
    demoRun(main,workspace,q,w.out);
catch err
    if isgraphics(ui)
        activity(ui,w.out,id,'user_failed',err.message);
        set(findall(ui,'Tag','WTCInstructions'),'String',{'Check your edits.';'Try again here';'or in chat.'});
    end
    errordlg(err.message,'Acycle | Run by myself','non-modal');
end
end
function cancelReview(main,ui,out)
if isgraphics(main)
    w=getappdata(main,'PendingWTC');
    if ~isempty(w)&&isequal(w.ui,ui)
        rmappdata(main,'PendingWTC');
        signalReview(out,struct('stage','review_closed','analysis_id',w.q.request_id,'event','user_cancelled'));
    end
end
delete(ui);
end
function activity(ui,out,id,event,detail)
% Review-local sequence survives an invalid edit and a later retry. Only the
% authoritative completed.json may signal success or closure.
n=getappdata(ui,'DemoSequence');if isempty(n),n=0;end
n=n+1;
record=struct('analysis_id',id,'event',event,'seq',n,'detail',detail(1:min(end,180)));
path=fullfile(fileparts(out),sprintf('interaction-%06d.json',n));
tmp=[path '.tmp'];fid=fopen(tmp,'w','n','UTF-8');
if fid<0,return;end
fprintf(fid,'%s',jsonencode(record));fclose(fid);
if movefile(tmp,path,'f'),setappdata(ui,'DemoSequence',n);end
end
function signalReview(out,record)
path=fullfile(fileparts(out),'completed.json');
tmp=[path '.tmp'];fid=fopen(tmp,'w','n','UTF-8');
assert(fid>=0,'Could not record the WTC result.');
fprintf(fid,'%s',jsonencode(record));fclose(fid);movefile(tmp,path,'f');
end
function v=publishManual(main,workspace,d,out)
try
    for ext={'png','svg','mat'}
        dst=fullfile(workspace,[d.dataset '-WTC-' d.job '.' ext{1}]);
        assert(~isfile(dst)&&~isfolder(dst),'Output file already exists.');
        copyfile(fullfile(out,['WTC.' ext{1}]),dst);
    end
    ctx=acgui.state(main);if ~isfield(ctx,'val1'),ctx.val1=1;end
    acgui.refresh(ctx,workspace);drawnow;
    v=struct('refreshed',true);
catch e
    v=struct('refreshed',false,'warning',e.message);
end
end
