function result=demoCore(main,workspace,q,out)
% Original CIP 1. Read only the participant image, never a solution curve.
assert(~isappdata(main,'WTCBusy')&&isempty(getappdata(main,'PendingWTC')),...
    'First finish or close the current parameter review.');
guard=accompat.masterPath(); %#ok<NASGU>
assert(endsWith(strrep(which('redconfML'),'\','/'),'/master/code/seriesanalysis/redconfML.m'),...
    'Acycle MTM backend not found in the demo desktop.');
im=imread(fullfile(workspace,'Signal_1.tif'));
assert(isequal(size(im),[1146 18 3]) && isa(im,'uint8'),'Unexpected RGB strip');
rgb=squeeze(median(double(im),2));
switch q.channel
    case 'luma',y=rgb*[.2126;.7152;.0722];
    case 'red',y=rgb(:,1);
    case 'green',y=rgb(:,2);
    case 'blue',y=rgb(:,3);
    otherwise,error('Invalid channel');
end
L=26.38;n=numel(y);dz=L/n;z=((1:n)'-.5)*dz;
v=detrend(y,'linear');
[~,~,~,mt]=redconfML(v,dz,2,2048,2,.2,.5/dz,0);
assert(size(mt,2)>=5&&all(isfinite(mt(:,[1 2 5])),'all'));
% A Hann spectrum is a sensitivity check on peak location, not significance.
nfft=16384;ft=(0:nfft/2)'/(nfft*dz);
w=.5-.5*cos(2*pi*(0:n-1)'/(n-1));
u=abs(fft(v.*w,nfft)).^2;u=u(1:numel(ft));
[s,ii]=peakIn(mt(:,1),mt(:,2),.2,.5);
[m,jj]=peakIn(mt(:,1),mt(:,2),3,8);
h=peakIn(ft,u,.2,.5);g=peakIn(ft,u,3,8);
T=[q.first_kyr q.second_kyr 405];lambda=[s s g];
depth=unique([0 4 7.5 15 22.5 25 L q.probe_m])';
ages=depth*(T./lambda);rates=100*lambda./T;
assert(all(diff(ages)>0,'all')&&all(abs(ages(end,:).*rates-100*L)<1e-8));
writematrix([z y],fullfile(out,'Proxy.txt'),'Delimiter','tab');
writematrix(mt,fullfile(out,'MTM.txt'),'Delimiter','tab');
tab=array2table([depth ages],'VariableNames',{'depth_m','A_kyr','B_kyr','C_kyr'});
writetable(tab,fullfile(out,'Ages.csv'));
f=figure('Visible','off','Position',[60 80 1170 725],'Color','w','NumberTitle','off',...
    'Name','Acycle | CIP 1 | Conditional clocks','PaperPositionMode','auto','InvertHardcopy','off');
try
    corePlot(f,im,z,y,mt,ft,u,depth,ages,T,lambda,q.channel);
    print(f,fullfile(out,'Core.png'),'-dpng','-r145');
    print(f,fullfile(out,'Core.svg'),'-dsvg','-painters');
    if q.show_result,set(f,'Visible','on');figure(f);drawnow;else,delete(f);end
catch err
    if isgraphics(f),delete(f);end
    rethrow(err)
end
result=struct('stage','comparison','channel',q.channel,'rows',n,'thickness_m',L,'dz_m',dz,...
    'short_mtm_m',s,'short_hann_m',h,'long_mtm_m',m,'long_hann_m',g,...
    'short_mtm_over_pointwise95',mt(ii,2)/mt(ii,5),'long_mtm_over_pointwise95',mt(jj,2)/mt(jj,5),...
    'period_kyr',T,'wavelength_m',lambda,'rate_cm_kyr',rates,'duration_kyr',ages(end,:),...
    'table',[depth ages],'visible',q.show_result);
end

function [lambda,index]=peakIn(f,p,lo,hi)
k=find(f>=1/hi&f<=1/lo);
peaks=k(p(k)>p(k-1)&p(k)>=p(k+1));
assert(~isempty(peaks),'No local maximum in the selected wavelength interval');
[~,i]=max(p(peaks));index=peaks(i);lambda=1/f(index);
end
