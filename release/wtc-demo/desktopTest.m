function desktopTest
root=getenv('DEMO_ROOT');addpath(root);
state=fullfile(root,'state');main=start_acycle;
evidence=fullfile(fileparts(fileparts(fileparts(mfilename('fullpath')))),'wtc-evidence');
if ~isfolder(evidence),mkdir(evidence);end
elapsed=tic;edited=false;clicked=false;invalid=false;ran=false;cancelled=false;
while ~isfile(fullfile(state,'client.done')) && toc(elapsed)<1000
    pause(.15);drawnow;
    if ~invalid&&isfile(fullfile(state,'invalid.now'))
        awaiting=getappdata(main,'PendingWTC');ui=awaiting.ui;
        h=acgui.state(ui);assert(strcmp(h.edit11.String,'300'));
        h.edit11.String='12.5';invalid=true;flag(state,'invalid');
    end
    if ~edited&&isfile(fullfile(state,'edit.now'))
        awaiting=getappdata(main,'PendingWTC');ui=awaiting.ui;
        h=acgui.state(ui);
        assert(strcmp(ui.Visible,'on')&&~isfield(h,'Rsq')&&isempty(getappdata(main,'ActiveWTC')));
        assert(strcmp(h.edit11.String,'12.5')&&isempty(h.edit11.Callback));
        assert(contains(h.edit1.String,'Cheng')&&contains(h.edit2.String,'LR04'));
        h.edit11.String='300';h.edit3.String='8';h.edit10.String='0.65';
        typeMC(ui,h,'500');
        assert(isempty(getappdata(main,'ActiveWTC')));
        try
            drawnow;pause(.25);
            capture=getframe(ui);imwrite(capture.cdata,fullfile(evidence,'Controls.png'));
        catch err
            disp(err.identifier)
        end
        edited=true;flag(state,'edited');
        disp('Review is visible, edits staged, no wavelet coherence calculated.');
    end
    if ~clicked&&isfile(fullfile(state,'select.now'))
        assert(edited&&~isgraphics(ui)&&isempty(getappdata(main,'PendingWTC')));
        d=getappdata(main,'ActiveWTC');f=d.cache.figwave;assert(isgraphics(f)&&strcmp(f.Visible,'on'));
        assert(d.params.monte_carlo==500 && d.params.min_period==8 && d.params.phase_threshold==.65);
        ax=findall(f,'Tag','AcycleWTCGrid');assert(isscalar(ax));
        xx=[355 400 400 440];yy=[23 23 41 41];
        % The Xvfb display has no window manager. Explicitly raise the plot
        % and calibrate canvas coordinates against MATLAB, not the X11 frame.
        other=d.cache.figxwt;set(other,'Visible','off');
        set(f,'Visible','off','Units','pixels','Position',[100 80 1400 820]);
        figure(f);set(f,'Visible','on','WindowButtonMotionFcn',@(src,evt)[]);drawnow;pause(.6);
        try
            rob=java.awt.Robot();fp=f.Position;ap=getpixelposition(ax,true);
            oldUnits=get(groot,'Units');set(groot,'Units','pixels');
            s=get(groot,'ScreenSize');set(groot,'Units',oldUnits);
            fprintf('Canvas: %s %s %s %s\n',mat2str(fp),mat2str(ap),mat2str(s),ax.YDir);
            sx=ap(3)/diff(ax.XLim);sy=ap(4)/diff(ax.YLim);
            if strcmp(ax.YDir,'normal'),sy=-sy;end
            xc=round(fp(1)+ap(1)+ap(3)/2-2);yc=round(s(4)-fp(2)-ap(2)-ap(4)/2+2);
            rob.mouseMove(xc,yc);pause(.4);drawnow;
            c=ax.CurrentPoint;fprintf('Center in WTC: %.3f %.3f | hit: %s\n',c(1,1),c(1,2),class(hittest(f)));
            for k=1:numel(xx)
                x=xc+sx*(xx(k)-c(1,1));y=yc+sy*(log2(yy(k))-c(1,2));
                rob.mouseMove(round(x),round(y));pause(.15);drawnow;
                rob.mousePress(1024);pause(.1);rob.mouseRelease(1024);pause(.25);drawnow;
                for attempt=1:30
                    if size(getappdata(f,'PickedWTC'),1)>=k,break;end
                    pause(.1);drawnow;
                end
                u=ax.CurrentPoint;fprintf('Click %d: %.3f %.3f | hit: %s | selected: %d\n',k,u(1,1),2^u(1,2),class(hittest(f)),size(getappdata(f,'PickedWTC'),1));
            end
        catch err
            disp(err.identifier);disp(err.message)
        end
        set(f,'WindowButtonMotionFcn',[],'Units','normalized');
        pts=getappdata(f,'PickedWTC');ok=size(pts,1)==4;
        if ok
            observed=d.cache.t(pts(:,1));actual=d.cache.period(pts(:,2));ok=all(abs(observed(:)-xx(:))<=2)&&all(abs(actual(:)-yy(:))<=1.1);
        end
        fprintf('Robot verified: %d | picks delivered: %d\n',ok,size(getappdata(f,'PickedWTC'),1));
        assert(numel(findall(ax,'Tag','PickedWTC'))==8);
        clicked=true;flag(state,'picked');
    end
    if ~ran&&isfile(fullfile(state,'manual.now'))
        prior=getappdata(main,'ActiveWTC');
        assert(~prior.params.arrows&&prior.params.max_period==100&&prior.params.min_period==10);
        w=getappdata(main,'PendingWTC');form=w.ui;
        h=acgui.state(form);assert(strcmp(h.pushbutton2.String,'Run by myself'));
        typeMC(form,h,'350');ran=true;
        pressAt(java.awt.Robot(),form,h.pushbutton2);
        for tries=1:300
            if ~isgraphics(form),break;end
            pause(.1);drawnow;
        end
        assert(~isgraphics(form),'Button did not complete.');
        d=getappdata(main,'ActiveWTC');
        assert(strcmp(d.review.executed_by,'user')&&d.params.monte_carlo==350);
        assert(isfile(fullfile(root,'workspace',[d.dataset '-WTC-' d.job '.svg'])));
        disp('Manual button verified: 350, chart retained, workspace updated.');
    end
    if ~cancelled&&isfile(fullfile(state,'cancel.now'))
        w=getappdata(main,'PendingWTC');close(w.ui);cancelled=true;
    end
end
assert(isfile(fullfile(state,'client.ok')),'Client failed; inspect the bridge log');
assert(clicked&&edited&&~isgraphics(ui));
assert(ok,'Synthetic coordinates alone do not verify the desktop mouse path.');
d=getappdata(main,'ActiveWTC');
assert(ran&&cancelled&&d.params.monte_carlo==350);
assert(isgraphics(d.cache.figwave)&&isgraphics(d.cache.figxwt));
ctx=acgui.state(main);listing=cellstr(ctx.listbox_acmain.String);
assert(any(contains(listing,'-WTC-'))&&any(contains(listing,'Cheng2016-mean.txt')));
disp('Form closed, WTC and XWT retained, redrawn after close, workspace verified.');
end
function flag(folder,name)
fid=fopen(fullfile(folder,name),'w');fclose(fid);
end
function typeMC(ui,h,number)
figure(ui);uicontrol(h.edit11);drawnow;pause(.35);
bot=java.awt.Robot();bot.setAutoDelay(50);
pressAt(bot,ui,h.edit11);
bot.keyPress(17);bot.keyPress(65);bot.keyRelease(65);bot.keyRelease(17);
for k=double(number)
    bot.keyPress(k);bot.keyRelease(k);
end
drawnow;pause(.35);
disp(['Typed MC without Tab: ' number]);
end

function pressAt(bot,ui,ctrl)
old=get(groot,'Units');set(groot,'Units','pixels');s=get(groot,'ScreenSize');set(groot,'Units',old);
u=ui.Units;ui.Units='pixels';fp=ui.Position;ui.Units=u;
cp=getpixelposition(ctrl,true);
x=fp(1)+cp(1)+cp(3)/2-2;
y=s(4)-(fp(2)+cp(2)+cp(4)/2-2);
bot.mouseMove(round(x),round(y));pause(.25);
bot.mousePress(1024);pause(.1);bot.mouseRelease(1024);pause(.4);drawnow;
end
