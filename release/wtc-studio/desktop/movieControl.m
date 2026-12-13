function result = movieControl(main,cfg,q)
% Recording-only controls. All targets are constrained to the current job.
assert(~isappdata(main,'WTCBusy'),'Acycle is busy.');
stopFile = fullfile(cfg.root,'state','STOP');
speed = max(.5,min(2,double(cfg.pace)));
waitFor(0);
switch q.action
    case 'movie_edit'
        w = getappdata(main,'PendingWTC');
        assert(~isempty(w) && isgraphics(w.ui) && strcmp(w.q.request_id,q.job) && ...
            strcmp(w.q.owner,q.owner) && strcmp(w.q.dataset,'lr04_etp') && w.q.review,...
            'This review is no longer active.');
        f=w.ui; h=acgui.state(f);
        figure(f); drawnow;
        assert(strcmp(h.edit1.String,'LR04_0_2000ka_4kyr.txt') && ...
            strcmp(h.edit2.String,'La2004_ETP_0_2000ka_4kyr.txt'),'Unexpected WTC inputs.');
        set(f,'Name','Acycle  |  WTC    ·    0–2000 ka    ·    Review parameters');
        initial=demoParams(h);
        assert(initial.monte_carlo==300 && initial.min_period==16 && initial.max_period==128 && initial.phase_threshold==.7,...
            'The initial review controls have changed.');
        waitFor(1.8);
        typeValue(h.edit11,'500','Monte Carlo pairs');
        typeValue(h.edit3,'8','Minimum displayed period  ·  kyr');
        typeValue(h.edit4,'256','Maximum displayed period  ·  kyr');
        typeValue(h.edit10,'0.65','Phase arrows  ·  minimum R²');
        uicontrol(h.pushbutton2); drawnow;
        a=demoParams(h);
        assert(a.monte_carlo==500 && a.min_period==8 && a.max_period==256 && ...
            a.phase_threshold==.65 && a.scale_step==.1 && a.padding && a.arrows && a.omega0==6,...
            'Review settings changed. Stopped before calculation.');
        set(f,'Name','Acycle  |  WTC    ·    Run by myself    ·    Scripted button press');
        button=h.pushbutton2; cb=button.Callback;
        assert(strcmp(button.Tag,'WTCManualRun') && isa(cb,'function_handle') && ...
            strcmp(button.Enable,'on'),'The Run button is unavailable.');
        liveRunPress(button,@waitFor);
        assert(strcmp(button.Style,'pushbutton')&&isequal(cb,button.Callback)&&...
            isgraphics(f)&&~isfile(stopFile),'Run was interrupted before the click.');
        setappdata(f,'LiveRunPressed',true);
        % Invoke exactly the callback of the visible Run button. No global click.
        feval(cb,button,[]);
        assert(~isgraphics(f),'MATLAB could not finish the button action. Check its dialog.');
        d=active();
        assert(d.params.monte_carlo==500 && d.params.min_period==8 && ...
            d.params.max_period==256 && d.params.phase_threshold==.65 && ...
            d.cache.dt==4 && isequal(d.cache.t(:),(0:4:2000)'),'Unexpected result.');
        setappdata(main,'WTCOriginalMatrix',d.cache.Rsq);
        setappdata(main,'XWTOriginalMatrix',d.cache.Wxy);
        showResult(d);
        waitFor(2.8);
        result=struct('manual_callback',true,'job',q.job);
    otherwise
        error('Unknown recording action.');
end

    function data=active()
        data=getappdata(main,'ActiveWTC');
        assert(~isempty(data) && strcmp(data.owner,q.owner) && strcmp(data.job,q.job) && ...
            strcmp(data.dataset,'lr04_etp') && isgraphics(data.cache.figwave),...
            'The selected WTC result has changed.');
    end
    function showResult(data)
        % The aligned panels share one figure in the Acycle column.
        figure(data.cache.figwave); drawnow;
        verifyPeriodWindow(data.cache.figwave,data.params);
    end
    function waitFor(seconds)
        t0=tic;
        while true
            drawnow;
            assert(isgraphics(main) && ~isfile(stopFile),'Recording stopped.');
            remain=seconds*speed-toc(t0);
            if remain<=0, break; end
            pause(min(.08,remain));
        end
    end
    function typeValue(ctrl,str,titleText)
        set(f,'Name',['Acycle  |  WTC    ·    ' titleText]);
        old=ctrl.BackgroundColor;
        ctrl.BackgroundColor=[1 .89 .57];
        uicontrol(ctrl); waitFor(.55);
        for a1=1:numel(str)
            ctrl.String=str(1:a1); waitFor(.19);
        end
        waitFor(.65); ctrl.BackgroundColor=old;
        assert(strcmp(ctrl.String,str),'Input control did not retain the new value.');
    end
end
