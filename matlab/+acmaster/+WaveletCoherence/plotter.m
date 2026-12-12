function [retval,id] = plotter(params,id)
% WaveletCoherence.plotter parameters: result plot_series plot_swap plot_2d plot_linelog plot_colorgrid plot_colormap plot_flipx plot_flipy plot_phase plot_coi plot_sl plot_log2pow pt1 pt2 Yticks unit unit_type.
% Source: https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/code/package/wavelet/wavecoh_readGUI.m
% Source: https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/code/package/wavelet/wavecoh_update_plots.m
if nargin < 2, id = []; end
[retval,id] = accompat.masterInvoke('WaveletCoherence-v3.1.1+dcba427/plotter',params,id,@execute);
end

function r = execute(p)
handles=struct('unit',p.unit,'unit_type',p.unit_type,'lang_choice',0,'main_unit_selection',0,'MonZoom',1);
handles.lang_id={'menu129','wave28','main34','main23','main21','main24','main12'};
handles.lang_var={'Wavelet coherence','Cross-wavelet','Unit','Depth','Time','Value','Series'};
handles.figwave=figure('Name','Acycle: Wavelet coherence','Color','white','Units','normalized');
handles.waveletGUIfig=handles.figwave;
plot_series = p.plot_series;
plot_swap = p.plot_swap;
plot_2d = p.plot_2d;
plot_linelog = p.plot_linelog;
plot_colorgrid = p.plot_colorgrid;
plot_colormap = p.plot_colormap;
plot_flipx = p.plot_flipx;
plot_flipy = p.plot_flipy;
plot_phase = p.plot_phase;
% The upstream WTC drawing script reads this variable in the caller's workspace.
% Match the Acycle dialog's 0.7 display threshold (distinct from significance).
wtcthreshold = .7; %#ok<NASGU>
plot_coi = p.plot_coi;
plot_sl = p.plot_sl;
plot_log2pow = p.plot_log2pow;
pt1 = p.pt1;
pt2 = p.pt2;
Yticks = p.Yticks;
datax=p.result.datax;
dat1y=p.result.dat1y;
dat2y=p.result.dat2y;
Rsq=p.result.Rsq;
Wxy=p.result.Wxy;
wtcsig=p.result.wtcsig;
sig95=p.result.sig95;
t=p.result.t;
dt=p.result.dt;
period=p.result.period;
coi=p.result.coi;
ArrowDensity=p.result.ArrowDensity;
ArrowSize=p.result.ArrowSize;
ArrowHeadSize=p.result.ArrowHeadSize;
sigmax=p.result.sigmax;
sigmay=p.result.sigmay;
method_sel=2;
handles.figxwt=figure('Name','Acycle: Cross-wavelet','Color','white','Units','normalized');
%% Copied from mingsongli/acycle@dcba4279168745b563e0535b954297023dd62fc7 code/package/wavelet/wavecoh_readGUI.m:L315-L315
xlim = [min(datax),max(datax)];
%% End copied source
wavecoh_update_plots;
% The GUI's fractional screen rectangle can be subpixel on headless workers.
if ~usejava('desktop')
    set([handles.figwave handles.figxwt],'Units','pixels','Position',[80 80 1200 750]);
    drawnow;
end
r=[];
end
