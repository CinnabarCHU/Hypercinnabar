function hostStudio
root=fullfile(getenv('STUDIO'),'Takes','take-20261213-000000-00000001');
state=fullfile(root,'state');
addpath(root);
main=start_acycle;
fprintf('Screen geometry in MATLAB\n')
unit=get(groot,'Units');set(groot,'Units','pixels');disp(get(groot,'ScreenSize'));set(groot,'Units',unit);
elapsed=tic;
while ~isfile(fullfile(state,'finished')) && toc(elapsed)<1050
    assert(isgraphics(main),'Acycle has closed.');
    drawnow;pause(.1)
end
assert(isfile(fullfile(state,'passed')),'Studio did not finish.');
d=getappdata(main,'ActiveWTC');
assert(isequaln(getappdata(main,'WTCOriginalMatrix'),d.cache.Rsq));
assert(size(getappdata(d.cache.figwave,'PickedWTC'),1)==4)
disp('WTC: matrix unchanged and four point IDs verified.')
end
