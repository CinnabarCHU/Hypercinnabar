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
set(ctx.edit_acfigmain_dir,'FontUnits','points','FontSize',13-2*small);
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
assert(size(getappdata(d.cache.figwave,'PickedWTC'),1)==4)
disp('WTC: matrix unchanged and four point IDs verified.')
reportBoth(d);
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
% Compare precisely the same four cells. No recomputing transforms or reading pixels.
h=d.cache;
x=findall(h.figwave,'Type','axes','Tag','AcycleXWTGrid');
w=findall(h.figwave,'Type','axes','Tag','AcycleWTCGrid');
assert(isscalar(x)&&isscalar(w)&&isequal(x.XLim,w.XLim)&&isequal(x.YLim,w.YLim));
assert(max(abs(x.Position([1 3])-w.Position([1 3])))<.001);
assert(numel(findall(x,'Tag','PickedXWT'))==8);
assert(isequaln(get(findall(x,'Type','image'),'CData'),log2(abs(h.Wxy/(h.sigmax*h.sigmay)))));
assert(isequaln(get(findall(w,'Type','image'),'CData'),h.Rsq));
disp('Aligned XWT and WTC in one figure, both matrices and mirrored marks verified.')
marks=getappdata(h.figwave,'PickedWTC');
rows=cell(1,size(marks,1));
for n=1:size(marks,1)
    i=marks(n,1);j=marks(n,2);
    px=abs(h.Wxy(j,i))/(h.sigmax*h.sigmay);
    rows{n}=struct('id',char('A'+n-1),'age_ka',h.t(i),'period_kyr',h.period(j),...
        'xwt_normalized_power',px,'xwt_display_log2',log2(px),'xwt_ratio95',h.sig95(j,i),...
        'wtc_R2',h.Rsq(j,i),'wtc_ratio95',h.wtcsig(j,i),'inside_coi',h.period(j)<=h.coi(i));
end
fid=fopen(fullfile(getenv('OUT'),'Comparison.json'),'wt');assert(fid>=0);
fprintf(fid,'%s',jsonencode(rows));fclose(fid);
end
