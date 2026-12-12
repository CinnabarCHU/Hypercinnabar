function handles=demoRedraw(handles,p)
% Rebuild only graphics from the cached Acycle coefficients after the form is gone.
Rsq=handles.Rsq;Wxy=handles.Wxy;wtcsig=handles.wtcsig;sig95=handles.sig95;
t=handles.t;dt=handles.dt;period=handles.period;coi=handles.coi;
datax=handles.datax;dat1y=handles.dat1y;dat2y=handles.dat2y;
ArrowDensity=handles.ArrowDensity;ArrowSize=handles.ArrowSize;ArrowHeadSize=handles.ArrowHeadSize;
sigmax=handles.sigmax;sigmay=handles.sigmay;
plot_sl=p.significance;plot_coi=p.coi;plot_phase=p.arrows;wtcthreshold=p.phase_threshold;
pt1=p.min_period;pt2=p.max_period;plot_colormap=p.palette;plot_colorgrid=[];
Yticks=[4 8 16 23 41 64 100 128 256];xlim=[min(datax),max(datax)];
method_sel=2;plot_series=p.plot_series;plot_swap=0;plot_flipx=0;plot_flipy=0;plot_linelog=0;plot_2d=1;
if isfield(handles,'figwave')&&isgraphics(handles.figwave),clf(handles.figwave);set(handles.figwave,'Units','normalized');end
if isfield(handles,'figxwt')&&isgraphics(handles.figxwt),clf(handles.figxwt);set(handles.figxwt,'Units','normalized');end
demoPlots;
set(demoAxis,'Tag','AcycleWTCGrid');
end
