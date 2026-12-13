function demoConfigure(h,q)
% Stage native controls without dispatching Acycle's eager compute callbacks.
ui=h.waveletGUIfig;
setappdata(ui,'AcycleDefaults',demoParams(h));
set(findall(ui,'Type','uicontrol'),'Callback',[]);
locked={h.edit1,h.edit2,h.edit7,h.edit8,h.edit6,h.edit9,h.popupmenu1,h.popupmenu2,...
    h.pushbutton1,h.pushbutton3,h.radiobutton1,h.radiobutton2,h.radiobutton3,h.radiobutton4,...
    h.checkbox4,h.checkbox5,h.checkbox6,h.checkbox7,h.checkbox10,h.checkbox11,h.checkbox12};
for k=1:numel(locked),set(locked{k},'Enable','inactive');end
set(h.edit3,'String',num2str(q.min_period));set(h.edit4,'String',num2str(q.max_period));
set(h.edit5,'String',num2str(q.scale_step));set(h.edit10,'String',num2str(q.phase_threshold));
set(h.edit11,'String',num2str(q.monte_carlo),'Position',[.65 .08 .17 .25]);
set(h.text13,'Position',[.39 .09 .26 .22],'String','MC pairs');
set(h.text4,'String','Min');set(h.text5,'String','Max');set(h.text6,'String','Scale step');
set(h.checkbox3,'Value',q.arrows,'String','Phase R² ≥');
set(h.edit10,'Position',[.205 .5 .07 .2]);
set(h.checkbox8,'Value',q.coi,'String','COI');set(h.checkbox9,'Value',q.significance,'String','95% contour');
set(h.checkbox1,'Value',q.padding);
names=h.popupmenu3.String;if ischar(names),names=cellstr(names);end
idx=find(strcmp(names,q.palette),1);assert(~isempty(idx),'Invalid palette.');
set(h.popupmenu3,'Value',idx);
if strcmp(q.dataset,'lr04_etp')
    set(h.edit8,'String','8 16 23 41 64 100 128 256');
else
    set(h.edit8,'String','4 8 16 23 41 64 100 128 256');
end
set(h.uipanel3,'Title','Run');
set(h.checkbox7,'Visible','off');
set(h.pushbutton2,'String','Run by myself','Visible','on','Enable','off',...
    'Position',[.04 .63 .92 .31],'ForegroundColor','white','BackgroundColor',[.00 .37 .39],...
    'FontSize',10,'Tag','WTCManualRun','Interruptible','off','BusyAction','cancel');
uicontrol(h.uipanel3,'Style','text','Units','normalized','Position',[.025 .02 .95 .55],...
    'Tag','WTCInstructions','String',{'Or tell DeepSeek';'"I am ready"';'in the same chat.'},...
    'ForegroundColor',[.05 .26 .30],'FontSize',10);
[~,small]=studioColumn();
if small, review=[.036 .145 .928 .68]; else, review=[.13 .18 .74 .60]; end
fs=14-2*small;
set(ui,'Name','Acycle | Review parameters and run here or in DeepSeek Harness',...
    'Units','normalized','Position',review,'NumberTitle','off');
set(findall(ui,'Type','uicontrol'),'FontUnits','points','FontSize',fs);
set(h.pushbutton2,'FontWeight','bold','FontSize',fs);
setappdata(ui,'Proposal',demoParams(h));
end
