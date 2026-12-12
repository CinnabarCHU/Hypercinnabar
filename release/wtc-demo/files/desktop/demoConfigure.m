function demoConfigure(h,q)
% Native Acycle controls remain interactive after this preset.
if isfield(q,'min_period'),set(h.edit3,'String',num2str(q.min_period));end
if isfield(q,'max_period'),set(h.edit4,'String',num2str(q.max_period));end
if isfield(q,'arrows'),set(h.checkbox3,'Value',double(q.arrows));end
if isfield(q,'coi'),set(h.checkbox8,'Value',double(q.coi));end
if isfield(q,'significance'),set(h.checkbox9,'Value',double(q.significance));end
if isfield(q,'palette')
    names=get(h.popupmenu3,'String');if ischar(names),names=cellstr(names);end;idx=find(strcmp(names,q.palette),1);
    assert(~isempty(idx),'Invalid palette.');set(h.popupmenu3,'Value',idx);
end
assert(str2double(h.edit3.String)<str2double(h.edit4.String),'Please choose increasing period limits.');
if strcmp(q.action,'run')
    set(h.edit10,'String','0.7');set(h.edit11,'String','300');
    set(h.edit8,'String','4 8 16 23 41 64 100 128 256');
    set(h.waveletGUIfig,'Units','normalized','Position',[.015 .49 .38 .42],'Visible','on');
end
drawnow;
end
