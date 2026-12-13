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
            strcmp(w.q.owner,q.owner) && strcmp(w.q.dataset,'china_lr04') && w.q.review,...
            'This review is no longer active.');
        f=w.ui; h=acgui.state(f);
        figure(f); drawnow;
        assert(strcmp(h.edit1.String,'Cheng2016-mean_0_640-bin1.txt') && ...
            strcmp(h.edit2.String,'LR04stack5320ka_0_640-rsp1.txt'),'Unexpected WTC inputs.');
        set(f,'Name','Acycle  |  WTC    ·    0–640 ka    ·    Review parameters');
        initial=demoParams(h);
        assert(initial.monte_carlo==300 && initial.min_period==4 && initial.phase_threshold==.7,...
            'The initial review controls have changed.');
        waitFor(1.8);
        typeValue(h.edit11,'500','Monte Carlo pairs');
        typeValue(h.edit3,'8','Minimum displayed period  ·  kyr');
        typeValue(h.edit10,'0.65','Phase arrows  ·  minimum R²');
        uicontrol(h.pushbutton2); drawnow;
        a=demoParams(h);
        assert(a.monte_carlo==500 && a.min_period==8 && a.max_period==128 && ...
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
            d.params.phase_threshold==.65 && numel(d.cache.t)==641,'Unexpected result.');
        setappdata(main,'WTCOriginalMatrix',d.cache.Rsq);
        showResult(d);
        waitFor(2.8);
        result=struct('manual_callback',true,'job',q.job);
    case 'movie_mark'
        d=active(); wtc=d.cache.figwave;
        showResult(d); waitFor(1);
        ax=findall(wtc,'Type','axes','Tag','AcycleWTCGrid');
        assert(isscalar(ax) && isempty(getappdata(wtc,'PickedWTC')), ...
            'Expected one new, unmarked grid.');
        ages=[355 400 400 440]; periods=[23 23 41 41];
        prev=[292 log2(15)];
        modes=cell(1,4);
        tipCleanup=onCleanup(@()liveTip(wtc,'hide')); %#ok<NASGU>
        for k=1:4
            [~,idx]=min(abs(log2(d.cache.period)-log2(periods(k))));
            target=[ages(k) log2(d.cache.period(idx))];
            set(wtc,'Name',sprintf('Acycle  |  China × LR04     %s    ·    %d ka    /    %.2f kyr', ...
                char(64+k),ages(k),d.cache.period(idx)));
            pointCue(ax,prev,target);
            demoPick(wtc,'add',ages(k),log2(periods(k)));
            pts=getappdata(wtc,'PickedWTC');
            assert(size(pts,1)==k && d.cache.t(pts(k,1))==ages(k) && pts(k,2)==idx,...
                'Unexpected time or scale at point %d.',k);
            readout=getappdata(wtc,'LiveReadout');
            assert(~isempty(readout)&&isgraphics(readout.handle)&&...
                strcmp(readout.point.id,char(64+k))&&readout.point.age_ka==ages(k)&&...
                isequaln(readout.point.R2,d.cache.Rsq(idx,pts(k,1))),'Readout does not match the selected grid.');
            modes{k}=readout.mode;
            prev=target;
            waitFor(max(1,min(9,cfg.tip_hold_seconds))/speed);
            liveTip(wtc,'hide');drawnow;
        end
        set(wtc,'Name','Acycle  |  China × LR04    ·    A–D    ·    23 and 41 kyr');
        result=demoEvidence(wtc,d);
        result.tip_modes=modes;
        assert(result.selection_count==4 && numel(findall(ax,'Tag','PickedWTC'))==8, ...
            'Expected four visible points.');
        waitFor(2);
    case 'movie_show'
        d=active();
        assert(size(getappdata(d.cache.figwave,'PickedWTC'),1)==4 && ...
            d.params.min_period==10 && d.params.max_period==100 && ~d.params.arrows && ...
            strcmp(d.params.palette,'turbo') && ...
            isequaln(d.cache.Rsq,getappdata(main,'WTCOriginalMatrix')) && ...
            numel(findall(d.cache.figwave,'Tag','PickedWTC'))==8,...
            'Redraw did not preserve the original matrix and all four marks.');
        showResult(d);
        set(d.cache.figwave,'Name','Acycle  |  China × LR04    ·    10–100 kyr    ·    A–D');
        result=struct('job',q.job,'verified',true);
    otherwise
        error('Unknown recording action.');
end

    function data=active()
        data=getappdata(main,'ActiveWTC');
        assert(~isempty(data) && strcmp(data.owner,q.owner) && strcmp(data.job,q.job) && ...
            strcmp(data.dataset,'china_lr04') && isgraphics(data.cache.figwave),...
            'The selected WTC result has changed.');
    end
    function showResult(data)
        % Keep the two real Acycle windows visible without depending on pixel coordinates.
        if isgraphics(data.cache.figxwt)
            set(data.cache.figxwt,'Units','normalized','Position',[.044 .155 .305 .506]);
            figure(data.cache.figxwt);
        end
        set(data.cache.figwave,'Units','normalized','Position',[.364 .155 .607 .674]);
        figure(data.cache.figwave); drawnow;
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
    function pointCue(ax,from,to)
        % Both marker layers are local to the plot and deleted before export.
        outer=line(ax,from(1),from(2),'Tag','RecordingCue','LineStyle','none',...
            'Marker','o','MarkerSize',16,'Color',[.05 .13 .22],'LineWidth',4,'HitTest','off');
        inner=line(ax,from(1),from(2),'Tag','RecordingCue','LineStyle','none',...
            'Marker','o','MarkerSize',16,'Color','w','LineWidth',2,'HitTest','off');
        cleanup=onCleanup(@()delete(findall(ax,'Tag','RecordingCue'))); %#ok<NASGU>
        for u=linspace(0,1,19)
            v=from+(to-from)*(u*u*(3-2*u));
            set([outer inner],'XData',v(1),'YData',v(2));
            waitFor(.032);
        end
        for radius=[19 23 27 24 20 16 12 9]
            set([outer inner],'MarkerSize',radius);waitFor(.037);
        end
    end
end
