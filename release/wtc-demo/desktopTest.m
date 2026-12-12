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
assert(contains(h.edit1.String,'Cheng') && contains(h.edit2.String,'LR04'));
ctx=acgui.state(main);listing=cellstr(ctx.listbox_acmain.String);
assert(any(contains(listing,'-WTC-')) && any(contains(listing,'Cheng2016-mean.txt')) && any(contains(listing,'LR04stack5320ka_0_640.txt')));
disp('Acycle working directory: imported observation, cleaned series, cut LR04, resampled pair and WTC files confirmed.');
assert(numel(findall(h.figwave,'Type','ColorBar'))==1);
try
    figure(fig);drawnow;pause(.4);
    sample=getframe(fig);
    imwrite(sample.cdata,fullfile(fileparts(fileparts(fileparts(mfilename('fullpath')))),'wtc-evidence','Controls.png'));
catch err
    fprintf('Could not snapshot Xvfb controls: %s\n',err.identifier);
end
disp('Visible analysis, WTC and XWT windows verified, including changed period bounds and arrows.');
end
