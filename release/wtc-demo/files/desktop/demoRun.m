function result=demoRun(main,workspace,q,out)
% The assigned Acycle desktop owns the UI, the cached coefficients and the export.
guard=accompat.masterPath(); %#ok<NASGU>
before=findall(groot,'Type','figure');
restore=onCleanup(@()acgui.scopeMaster(before)); %#ok<NASGU>
if strcmp(q.action,'refresh')
    ctx=acgui.state(main);
    if ~isfield(ctx,'val1'),ctx.val1=1;end
    acgui.refresh(ctx,workspace);drawnow;
    listing=cellstr(ctx.listbox_acmain.String);
    result=struct('refreshed',true,'folder',ctx.edit_acfigmain_dir.String,...
        'count',numel(listing),'china_visible',any(contains(listing,'Cheng2016.txt')),...
        'prepared_visible',any(contains(listing,'Cheng2016-mean_0_640-bin1.txt')),...
        'lr_visible',any(contains(listing,'LR04stack5320ka_0_640-rsp1.txt')));
    return
end
if strcmp(q.action,'run')
    if strcmp(q.dataset,'lr04')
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
    oldrng=rng;reset=onCleanup(@()rng(oldrng)); %#ok<NASGU>
    rng(seed,'twister');
    ui=demoWaveletGUI(ctx);
    setappdata(ui,'DemoDataset',q.dataset);
    setappdata(main,'DemoUI',ui);
else
    ui=getappdata(main,'DemoUI');
    assert(isscalar(ui)&&isgraphics(ui),'Run a demo first. The parameter window was closed.');
end
handles=acgui.state(ui);dataset=getappdata(ui,'DemoDataset');
assert(get(handles.popupmenu1,'Value')==2,'Choose Grinsted WTC or start a new demonstration.');
assert(isfield(handles,'Rsq')&&isgraphics(handles.figwave),'The WTC figure was closed. Start a new demo.');
if strcmp(q.action,'restyle')
    assert(handles.checkbox7.Value==0,'Turn off Save result before restyling.');
    demoConfigure(handles,q);
    handles.wavehastorerun=0;
    demoRead;
    demoPlots;
    acgui.state(ui,handles);
end
wtc=handles.figwave; cross=handles.figxwt;
if isgraphics(cross)
    set(cross,'Name',['Acycle XWT | ' dataset],'Visible','on');
end
set(wtc,'Name',['Acycle WTC | ' dataset],'Visible','on','PaperPositionMode','auto','InvertHardcopy','off');
figure(wtc);drawnow;
R2=handles.Rsq;age=handles.t;coi=handles.coi;period=handles.period;
ratio95=handles.wtcsig;phase=angle(handles.Wxy);
if strcmp(dataset,'lr04'),band=[36 46];else,band=[18 24];end
ok=period(:)>=band(1) & period(:)<=band(2) & period(:)<=coi(:)';
assert(all(isfinite(R2(ok)))&&any(ok,'all'),'No valid WTC cells.');
assert(isequal(size(R2),[numel(period) numel(age)]),'WTC grid shape mismatch.');
first=handles.edit1.String;second=handles.edit2.String;
set(wtc,'PaperPositionMode','auto');
print(wtc,fullfile(out,'WTC.svg'),'-dsvg','-painters');
print(wtc,fullfile(out,'WTC.png'),'-dpng','-r150');
save(fullfile(out,'WTC.mat'),'R2','age','period','phase','coi','ratio95','band','first','second','-v7');
result=struct('dataset',dataset,'series_1',first,'series_2',second,'band_kyr',band,...
    'median_R2',median(R2(ok)),'coverage95',mean(ratio95(ok)>1),...
    'phase_concentration',abs(mean(exp(1i*phase(ok)))),'n',numel(age),...
    'min_period',str2double(handles.edit3.String),'max_period',str2double(handles.edit4.String),...
    'arrows',logical(handles.checkbox3.Value),'window',ui.Number,'figure',wtc.Number,...
    'visible',strcmp(ui.Visible,'on')&&strcmp(wtc.Visible,'on'),'source','Acycle waveletGUI / wtcML');
end
