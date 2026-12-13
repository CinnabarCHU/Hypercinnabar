function hostStudio
root=fullfile(getenv('STUDIO'),'Takes','take-20261213-000000-00000001');
state=fullfile(root,'state');
addpath(root);
main=start_acycle;
fprintf('Screen geometry in MATLAB\n')
unit=get(groot,'Units');set(groot,'Units','pixels');disp(get(groot,'ScreenSize'));set(groot,'Units',unit);
% Use only the actual Acycle figures in the batch MATLAB process.
[box,small]=studioColumn();
set(main,'Units','pixels','OuterPosition',box);
ctx=acgui.state(main);
set(ctx.listbox_acmain,'FontUnits','points','FontSize',17-3*small);
set(ctx.edit_acfigmain_dir,'FontUnits','points','FontSize',13-3*small);
if small,compactControls(main);end
drawnow;
last='';
request=fullfile(state,'focus.json');
elapsed=tic;
while ~isfile(fullfile(state,'finished')) && toc(elapsed)<1050
    assert(isgraphics(main),'Acycle has closed.');
    if isfile(request)
        cmd=jsondecode(fileread(request));
        if ~strcmp(cmd.token,last)
            stageFigures(main,strcmp(cmd.target,'matlab'));
            fid=fopen(fullfile(state,'layers.txt'),'wt');assert(fid>=0);
            fprintf(fid,'%s',cmd.token);fclose(fid);
            last=cmd.token;
        end
    end
    drawnow;pause(.08)
end
assert(isfile(fullfile(state,'passed')),'Studio did not finish.');
d=getappdata(main,'ActiveWTC');
assert(isequaln(getappdata(main,'WTCOriginalMatrix'),d.cache.Rsq));
assert(strcmp(d.dataset,'lr04_etp') && size(getappdata(d.cache.figwave,'PickedWTC'),1)==2)
assert(isequaln(getappdata(main,'XWTOriginalMatrix'),d.cache.Wxy));
disp('LR04/ETP spectra and two selections preserved.')
reportBoth(d);
end

function compactControls(main)
% At 480 px MATLAB truncates even File/Edit. Keep every menu and callback,
% putting secondary groups under More in this recording-only window.
items=findall(main,'-depth',1,'Type','uimenu');
groups={'Basic Series','Math','Univariate','Multivariate','Bivariate'};
more=[];
for k=1:numel(groups)
    for n=1:numel(items)
        item=items(n);
        if isequal(item.Parent,main)&&strcmpi(strtrim(strrep(item.Text,'&','')),groups{k})
            if isempty(more),more=uimenu(main,'Text','More');end
            item.Parent=more;
        end
    end
end
for ctrl=reshape(findall(main,'Type','uicontrol','Style','popupmenu'),1,[])
    units=ctrl.Units; ctrl.Units='normalized'; pos=ctrl.Position;
    if pos(2)>.8 && pos(1)>.50 && pos(3)<.4
        if pos(1)>.79,pos([1 3])=[.797 .175];else,pos([1 3])=[.467 .31];end
        ctrl.Position=pos;
    end
    ctrl.Units=units;
end
end

function stageFigures(main,show)
pending=getappdata(main,'PendingWTC');
data=getappdata(main,'ActiveWTC');
if ~isempty(data) && isgraphics(data.cache.figwave)
    studioFloat(data.cache.figwave,show);
elseif ~isempty(pending) && isgraphics(pending.ui)
    if show,figure(main);drawnow;end
    studioFloat(pending.ui,show);
else
    studioFloat(main,show);
end
drawnow;
end

function reportBoth(d)
% Verify the shared axes and the final phase display.
h=d.cache;
verifyPeriodWindow(h.figwave,d.params);
x=findall(h.figwave,'Type','axes','Tag','AcycleXWTGrid');
w=findall(h.figwave,'Type','axes','Tag','AcycleWTCGrid');
assert(isscalar(x)&&isscalar(w)&&isequal(x.XLim,w.XLim)&&isequal(x.YLim,w.YLim));
assert(max(abs(x.Position([1 3])-w.Position([1 3])))<.001);
assert(numel(findall(x,'Tag','PickedXWT'))==4 && numel(findall(w,'Tag','PickedWTC'))==4);
assert(~d.params.significance && d.params.arrows && d.params.full_phase && d.params.coi);
assert(strcmp(d.params.palette,'turbo') && d.params.phase_threshold==0);
assert(isempty(findall(x,'Type','contour')) && isempty(findall(w,'Type','contour')));
for ax=[x w]
    info=getappdata(ax,'PhaseSamples');
    assert(info.drawn==info.rows*info.columns && info.below_065>0);
end
assert(d.params.min_period==8 && d.params.max_period==256 && h.dt==4);
assert(all(ismember([3 8],x.YTick)) && all(ismember([3 8],w.YTick)));
assert(isequal(x.XLim,[0 2000]) && isequal(h.t(:),(0:4:2000)'));
assert(isequaln(get(findall(x,'Type','image'),'CData'),log2(abs(h.Wxy/(h.sigmax*h.sigmay)))));
assert(isequaln(get(findall(w,'Type','image'),'CData'),h.Rsq));
disp('Balanced spectra, two marked points, 501 matched ages verified.')
end
