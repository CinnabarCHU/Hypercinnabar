function liveRunPress(button,waitFor)
% Give the same uicontrol a visible down and up state. MATLAB's ordinary
% pushbutton has no persistent down state. Restore its actual Callback before
% the one dispatch in movieControl. Never inject an operating-system click.
assert(isgraphics(button,'uicontrol') && strcmp(button.Style,'pushbutton'),...
    'Expected the native Acycle Run pushbutton.');
old=get(button,{'Style','Value','Enable','Callback','BackgroundColor','ForegroundColor','Position','String'});
guard=onCleanup(@()restoreButton(button,old)); %#ok<NASGU>
set(button,'Callback',[],'Enable','inactive','BackgroundColor',[.04 .48 .49]);
waitFor(.38);
pos=old{7};
down=pos;
down(1)=pos(1)+.012*pos(3);
down(2)=pos(2)-.025*pos(4);
down(3)=pos(3)*.976;
down(4)=pos(4)*.97;
set(button,'Style','togglebutton','Value',button.Max,'Position',down,...
    'BackgroundColor',[.02 .24 .27],'ForegroundColor',[1 1 1]);
waitFor(.32);
assert(button.Value==button.Max,'Run did not enter its down state.');
set(button,'Value',button.Min,'Position',pos,'BackgroundColor',old{5});
waitFor(.19);
assert(button.Value==button.Min,'Run did not return to its up state.');
end

function restoreButton(b,old)
if ~isgraphics(b),return;end
set(b,'Style',old{1},'Value',old{2},'BackgroundColor',old{5},...
    'ForegroundColor',old{6},'Position',old{7},'String',old{8},...
    'Callback',old{4},'Enable',old{3});
end
