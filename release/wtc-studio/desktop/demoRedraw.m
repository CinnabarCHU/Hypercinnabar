function h=demoRedraw(h,p)
% Studio display only. Both transforms and their significance fields come
% from the same Acycle calculation. Keep the WTC figure as the pick target.
[box,small]=studioColumn();
if isfield(h,'figwave')&&isgraphics(h.figwave,'figure')
    f=h.figwave;
    if isappdata(f,'AgeLink'),rmappdata(f,'AgeLink');end
    clf(f);
else
    f=figure('Visible','off','MenuBar','none','ToolBar','none','NumberTitle','off',...
        'Name','Acycle  |  XWT + WTC','Color','w','Units','pixels','OuterPosition',box);
end
h.figwave=f;
set(groot,'CurrentFigure',f);
fs=14-3*small;
t=h.t(:); per=h.period(:); bounds=[min(t) max(t)];
left=.122; width=.765;
ticks=linspace(bounds(1),bounds(2),9);
if diff(bounds)==640,ticks=0:80:640;elseif diff(bounds)==2000,ticks=0:250:2000;end
if p.plot_series
    r=[.863 .089;.718 .089;.398 .25;.078 .25];
    a=trace(h.dat1y,h.edit1.String,r(1,:),[.09 .32 .38],1);
    b=trace(h.dat2y,h.edit2.String,r(2,:),[.44 .27 .16],2);
else
    r=[0 0;0 0;.545 .395;.078 .395];
end
power=log2(abs(h.Wxy/(h.sigmax*h.sigmay)));
peak=max(3,max(power(:)));
x=map(power,[-peak peak],h.sig95,h.sig95>=1,r(3,:),'AcycleXWTGrid',...
    'XWT   |   Cross-wavelet power (log_2)',ceil(-peak):floor(peak));
w=map(h.Rsq,[0 1],h.wtcsig,h.Rsq>=p.phase_threshold,r(4,:),'AcycleWTCGrid',...
    'WTC   |   Wavelet coherence (R^2)',0:.2:1);
x.XTickLabel={};
xlabel(w,'Age (ka)','FontSize',fs+1);
% Only the Age limits are shared. Re-autoscaling period to include the
% tiny COI endpoints would squeeze the measured spectrum into a strip.
if p.plot_series, shared=[a b x w];else, shared=[x w];end
set(shared,'XLim',bounds,'XLimMode','manual');
setappdata(f,'AgeLink',linkprop(shared,'XLim'));
colormap(f,feval(char(p.palette),256));
set([x w],'YLim',log2([p.min_period p.max_period]),'YLimMode','manual');
drawnow;
verifyPeriodWindow(f,p);

    function ax=panel(dim)
        pos=[left dim(1) width dim(2)];
        ax=axes('Parent',f,'Units','normalized','PositionConstraint','innerposition',...
            'Position',pos,'FontSize',fs,'FontName','Helvetica','Box','on',...
            'TickDir','out','XLim',bounds,'XTick',ticks,'NextPlot','add','Layer','top');
        ax.Toolbar.Visible='off';
    end
    function ax=trace(series,name,dim,c,num)
        ax=panel(dim);
        plot(ax,h.datax,series,'Color',c,'LineWidth',.8);
        set(ax,'XTickLabel',[],'XGrid','on','GridAlpha',.17);
        if contains(name,'Cheng2016')
            label='China caves   |   \delta^{18}O (‰)';
        elseif contains(name,'La2004')
            label='La04 ETP';
        elseif contains(name,'LR04')
            label='LR04   |   \delta^{18}O (‰)';
        else
            label=sprintf('Series %d',num);
        end
        title(ax,label,'FontSize',fs+1,'Color',c);
    end
    function ax=map(z,range,ratio,keep,dim,tag,label,cbticks)
        ax=panel(dim); pos=ax.Position;
        imagesc(ax,t,log2(per),z);
        yt=[4 8 16 23 41 64 100 128 256];
        yt=yt(yt>=p.min_period & yt<=p.max_period);
        set(ax,'YDir','reverse','YLim',log2([p.min_period p.max_period]),...
            'YTick',log2(yt),'YTickLabel',string(yt),'CLim',range,'Tag',tag);
        cb=colorbar(ax,'eastoutside');
        cb.Units='normalized'; cb.Position=[.908 dim(1) .018 dim(2)];
        cb.Ticks=cbticks; cb.FontSize=fs-1;
        ax.Position=pos;
        if p.arrows
            full=isfield(p,'full_phase') && p.full_phase;
            ph=angle(h.Wxy);
            if ~full,ph(~keep)=NaN;end
            stepT=max(1,round(numel(t)/(26-5*small)));
            stepP=max(1,round(numel(per)/(28-5*small)));
            ti=max(1,floor(stepT/2)):stepT:numel(t);
            pi1=max(1,floor(stepP/2)):stepP:numel(per);
            if full
                % One arrow per display sample, including low-coherence regions.
                % Thin in screen space only. Neither transform is changed.
                rows=find(per>=p.min_period & per<=p.max_period);
                nrow=10+4*~small; ncol=21+9*~small;
                ti=round(1+((1:ncol)-.5)*(numel(t)-1)/ncol);
                pi1=rows(round(1+((1:nrow)-.5)*(numel(rows)-1)/nrow));
                pi1=pi1(:)';
                sample=ph(pi1,ti);
                assert(all(isfinite(sample(:))),'Missing phases in full field.');
                setappdata(ax,'PhaseSamples',struct('rows',nrow,'columns',ncol,...
                    'time_indices',ti,'period_indices',pi1,'drawn',numel(sample),...
                    'below_original_mask',nnz(~keep(pi1,ti)),'below_065',nnz(h.Rsq(pi1,ti)<.65)));
            end
            set(f,'CurrentAxes',ax);
            phaseplot(t(ti),log2(h.period(pi1)),ph(pi1,ti),h.ArrowSize,h.ArrowHeadSize);
        end
        if p.coi
            tt=[t([1 1])-h.dt*.5;t;t([end end])+h.dt*.5];
            % Clip the shading polygon to the display limits, never the cached COI.
            shade=[per(end);per(1);h.coi(:);per(1);per(end)];
            shade=max(p.min_period,min(p.max_period,shade));
            fill(ax,tt,log2(shade),'w','FaceAlpha',.35,'EdgeColor','none');
        end
        if p.significance
            contour(ax,t,log2(per),ratio,[1 1],'k','LineWidth',1.3);
        end
        title(ax,label,'FontSize',fs+1);
        ylabel(ax,'Period (kyr)','FontSize',fs);
        ax.Position=pos;
    end
end
