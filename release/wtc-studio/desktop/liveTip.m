function mode=liveTip(f,action,marker)
% Use the very same snapped cells as demoEvidence. The parent line has one
% point, so its native tip gets one numeric value per row. Never expose log2
% coordinates or sample the colormap. All temporary tips are removed on export.
mode='';
if ~isgraphics(f),return;end
if isappdata(f,'LiveReadout')
    prev=getappdata(f,'LiveReadout');
    rmappdata(f,'LiveReadout');
    if isgraphics(prev.handle),delete(prev.handle);end
end
if strcmp(action,'hide'),return;end
if ~strcmp(action,'show')||nargin<3||~isgraphics(marker)||~isappdata(f,'LiveTipSource'),return;end
d=getappdata(f,'LiveTipSource');
ev=demoEvidence(f,d);
if ev.selection_count<1,return;end
p=ev.points{end};
ax=ancestor(marker,'axes');
x=marker.XData(1);y=marker.YData(1);
assert(x==p.age_ka && abs(y-log2(p.period_kyr))<1e-8,'Point and readout are out of sync.');
west=x>=mean(ax.XLim);
north=(y>=mean(ax.YLim))==strcmp(ax.YDir,'reverse');
if north,side='north';else,side='south';end
if west,side=[side 'west'];else,side=[side 'east'];end
if p.within_coi,coi='inside COI';else,coi='outside COI';end
[~,small]=studioColumn();font=14-2*small;
tip=[];
try
    % Native data tip. X and Y here are kept separate from the labels.
    tpl=marker.DataTipTemplate;
    tpl.Interpreter='none';
    tpl.FontSize=font;
    tpl.DataTipRows=[...
        dataTipTextRow([p.id '   Age (ka)'],double(p.age_ka),'%.0f'),...
        dataTipTextRow('Period (kyr)',double(p.period_kyr),'%.2f'),...
        dataTipTextRow('R²',double(p.R2),'%.4f'),...
        dataTipTextRow('Phase (°)',double(p.phase_deg),'%.1f'),...
        dataTipTextRow('R² / 95% threshold',double(p.ratio95),'%.4f'),...
        dataTipTextRow(['COI (kyr)  ·  ' coi],double(p.coi_kyr),'%.1f')];
    tip=datatip(marker,'DataIndex',1,'Location',side);
    set(tip,'Visible','on');
    drawnow;
    assert(isgraphics(tip) && strcmp(tip.Visible,'on'),'Native data tip unavailable.');
    mode='datatip';
catch
    % Older graphics backends may not support customized native rows.
    if ~isempty(tip)&&isgraphics(tip),delete(tip);end
    dx=.032*diff(ax.XLim);dy=.075*diff(ax.YLim);
    if west,dx=-dx;hor='right';else,hor='left';end
    if north,ver='bottom';else,ver='top';end
    if north==strcmp(ax.YDir,'reverse'),dy=-dy;end
    lines={sprintf('%s    %.0f ka    ·    %.2f kyr',p.id,p.age_ka,p.period_kyr);...
        sprintf('R²  %.4f     Phase  %+.1f°',p.R2,p.phase_deg);...
        sprintf('R² / 95%% threshold   %.4f',p.ratio95);...
        sprintf('%s   ·   %.1f kyr',coi,p.coi_kyr)};
    tip=text(ax,x+dx,y+dy,lines,'Tag','LiveWTCReadout','Interpreter','none',...
        'FontSize',font,'FontName','Helvetica','BackgroundColor','white','Color',[.06 .13 .21],...
        'EdgeColor',[.24 .35 .40],'Margin',7,'HorizontalAlignment',hor,...
        'VerticalAlignment',ver,'HitTest','off','PickableParts','none','Clipping','off');
    mode='text';
    drawnow;
end
setappdata(f,'LiveReadout',struct('handle',tip,'point',p,'mode',mode));
end
