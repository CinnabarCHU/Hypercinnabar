function corePlot(fig,im,z,y,mt,ft,u,depth,ages,T,lambda,channel)
ink=[.09 .17 .25];teal=[0 .43 .43];colors=[teal;.77 .31 .12;.34 .32 .63];
label([.061 .925 .88 .057],'CIP 01    /    One core, three conditional clocks',19,ink);
label([.062 .875 .88 .046],sprintf('Late Miocene   |   RGB core   /   %s     -     1,146 rows over 26.38 m     -     Top at left',channel),11,ink);
a=axes('Parent',fig,'Position',[.069 .804 .88 .065]);
image(a,[z(1) z(end)],[1 18],permute(im,[2 1 3]));axis(a,'off');xlim(a,[0 26.38]);
a=chart([.069 .649 .88 .13]);
plot(a,z,y,'Color',teal,'LineWidth',.9);xlim(a,[0 26.38]);ylabel(a,'Intensity');xlabel(a,'Depth below top (m)');
a=chart([.070 .19 .387 .342]);set(a,'XScale','log');hold(a,'on')
k=mt(:,1)>=.1 & mt(:,1)<=6.6; j=ft>=.1 & ft<=6.6;
plot(a,1./mt(k,1),mt(k,2)/max(mt(k,2)),'Color',ink,'LineWidth',1.5);
plot(a,1./ft(j),u(j)/max(u(j)),'Color',[.77 .56 .27],'LineWidth',.95);
xline(a,lambda(1),'--','Color',teal);xline(a,lambda(3),'--','Color',colors(3,:));
xlim(a,[.15 10]);ylim(a,[0 1.07]);xticks(a,[.2 .35 .6 1 2 3 5 8]);
legend(a,{'Acycle MTM','Hann FFT'},'Location','northeast','Box','off','FontSize',9);
xlabel(a,'Wavelength (m)');ylabel(a,'Relative power');
title(a,'01   Depth spectrum','FontSize',12,'Color',ink,'HorizontalAlignment','center');
a=chart([.557 .19 .392 .342]);hold(a,'on');ln=gobjects(1,3);names=cell(1,3);
for k=1:3
    ln(k)=plot(a,depth,ages(:,k)/1000,'-o','Color',colors(k,:),'MarkerSize',4,'MarkerFaceColor','w','LineWidth',1.7);
    names{k}=sprintf('%c   %g kyr   /   %.3f Myr',64+k,T(k),ages(end,k)/1000);
end
xlim(a,[0 26.38]);ylim(a,[0 1.1*max(ages(end,:))/1000]);
legend(a,ln,names,'Location','northwest','Box','off','FontSize',9);
xlabel(a,'Depth below top (m)');ylabel(a,'Elapsed time from top (Myr)');
title(a,'02   Floating ages','FontSize',12,'Color',ink);
label([.062 .055 .90 .05],sprintf('A + B    %.3f m (MTM)        C    %.3f m (Hann)        |        Constant rates; orbital assignments are hypotheses.',lambda(1),lambda(3)),11,ink);
label([.062 .015 .90 .04],'ACYCLE AGENT TOOLKIT      /      Signal 1     -     Sinnesael et al. (2019)     -     doi:10.5281/zenodo.7556983',9,[.29 .37 .42]);
    function ax=chart(pos)
        ax=axes('Parent',fig,'Position',pos,'FontSize',10,'TickDir','out','Box','off','YGrid','on','GridAlpha',.12,'XColor',ink,'YColor',ink,'NextPlot','add');
    end
    function label(pos,txt,sz,col)
        annotation(fig,'textbox',pos,'String',txt,'Interpreter','none','FontSize',sz,'Color',col,'EdgeColor','none','FontWeight','normal','VerticalAlignment','middle');
    end
end
