function demoPick(f,action,varargin)
% Coordinates on the displayed WTC axes are ka and log2(kyr).
if ~isgraphics(f),return;end
ax=findall(f,'Type','axes','Tag','AcycleWTCGrid');
if ~isscalar(ax),return;end
age=getappdata(f,'WTCage');period=getappdata(f,'WTCperiod');pts=getappdata(f,'PickedWTC');
if strcmp(action,'mouse')
    hit=hittest(f);
    if isempty(hit)||~isequal(ancestor(hit,'axes'),ax)&&~isequal(hit,ax),return;end
    c=ax.CurrentPoint;
    switch f.SelectionType
        case 'normal',action='add';varargin={c(1,1),c(1,2)};
        case 'alt',action='undo';
        case 'extend',action='clear';
        otherwise,return
    end
end
switch action
    case 'add'
        x=varargin{1};y=varargin{2};
        if ~isfinite(x)||~isfinite(y)||x<ax.XLim(1)||x>ax.XLim(2)||y<ax.YLim(1)||y>ax.YLim(2),return;end
        [~,i]=min(abs(age-x));
        [dist,j]=min(abs(log2(period)-y));
        if dist>0.501*median(diff(log2(period)))||size(pts,1)>=8||any(pts(:,1)==i & pts(:,2)==j),return;end
        pts(end+1,:)=[i,j];
    case 'undo'
        if ~isempty(pts),pts(end,:)=[];end
    case 'clear'
        pts=zeros(0,2);
    case 'paint'
        try disableDefaultInteractivity(ax);catch,end
end
liveTip(f,'hide');
setappdata(f,'PickedWTC',pts);
last=[];
delete(findall(ax,'Tag','PickedWTC'));
other=findall(f,'Type','axes','Tag','AcycleXWTGrid');
delete(findall(f,'Tag','PickedXWT'));
[~,small]=studioColumn();
for n=1:size(pts,1)
    x=age(pts(n,1));y=log2(period(pts(n,2)));
    if x<ax.XLim(1)||x>ax.XLim(2)||y<ax.YLim(1)||y>ax.YLim(2),continue;end
    dot=line(ax,x,y,'LineStyle','none','Marker','o','MarkerSize',9-2*small,'MarkerFaceColor',[.10 .17 .25],...
        'MarkerEdgeColor','w','LineWidth',1.6,'HitTest','off','Tag','PickedWTC');
    if n==size(pts,1),last=dot;end
    dx=(.013+.004*small)*diff(ax.XLim);if x>ax.XLim(2)-4*dx,dx=-3.2*dx;end
    letter=text(ax,x+dx,y,char(64+n),'BackgroundColor','w','Color',[.1 .17 .25],...
        'Margin',1,'FontWeight','bold','FontSize',13-2*small,'HitTest','off','Tag','PickedWTC','Clipping','on');
    if isscalar(other)
        set(copyobj(dot,other),'Tag','PickedXWT');
        set(copyobj(letter,other),'Tag','PickedXWT');
    end
end
if ~isempty(last)&&any(strcmp(action,{'add','undo'}))
    liveTip(f,'show',last);
end
drawnow limitrate
end
