function desktopTest
dirroot=getenv('DEMO_ROOT');
addpath(dirroot);main=start_acycle;
elapsed=tic;
while ~isfile(fullfile(dirroot,'state','client.done')) && toc(elapsed)<900
    pause(.2);drawnow;
end
assert(isfile(fullfile(dirroot,'state','client.done')),'Client timeout');
assert(isfile(fullfile(dirroot,'state','client.ok')),'Client failed; inspect the bridge log');
fig=getappdata(main,'DemoUI');h=acgui.state(fig);
assert(strcmp(fig.Visible,'on') && strcmp(h.figwave.Visible,'on') && strcmp(h.figxwt.Visible,'on'));
assert(h.popupmenu1.Value==2 && h.checkbox3.Value==0);
assert(strcmp(h.edit3.String,'10') && strcmp(h.edit4.String,'100'));
assert(contains(h.edit1.String,'LR04') && contains(h.edit2.String,'La04'));
disp('Visible analysis, WTC and XWT windows verified, including changed period bounds and arrows.');
end
