function studioFloat(f,raised)
% Keep only the named, live Acycle figure above the visible Harness window.
% R2024a uses classic Java figures. Never activate the whole MATLAB desktop.
if ~isscalar(f)||~isgraphics(f,'figure'),return;end
if raised,figure(f);drawnow;end
win=getappdata(f,'StudioPeer');
if isempty(win) && ~raised,return;end
if isempty(win)
    % The classic figure peer exists only after first paint.
    try
        peer=get(f,'JavaFrame');
        win=peer.getFigurePanelContainer.getTopLevelAncestor;
    catch
        win=[];
    end
    if isempty(win)
        frames=java.awt.Frame.getFrames();
        for k=1:numel(frames)
            if frames(k).isShowing() && ~isempty(f.Name) && endsWith(char(frames(k).getTitle()),f.Name)
                win=frames(k);
                break
            end
        end
    end
    if isempty(win)
        disp('Using figure foreground ordering without a Swing peer.');
        return
    end
    setappdata(f,'StudioPeer',win);
end
try
    javaMethodEDT('setAlwaysOnTop',win,logical(raised));
    if raised,javaMethodEDT('toFront',win);end
catch
    if raised,figure(f);end
end
drawnow;
end
