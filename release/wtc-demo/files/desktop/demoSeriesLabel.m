function demoSeriesLabel(name,k)
% Follow the native GUI's input swap, not the original series ordering.
switch name
    case {'LR04stack5320ka_0_640-rsp1.txt','LR04stack5320ka_0_2600-rsp1.txt'}, label={'LR04','\delta^{18}O (‰)'};
    case 'Cheng2016-mean_0_640-bin1.txt', label={'China caves','\delta^{18}O (‰)'};
    case 'La04_obliquity.txt',    label={'La04','Obliquity (rad)'};
    case 'La04_precession.txt',   label={'La04','Precession'};
    otherwise,                    label=sprintf('Series %d',k);
end
ylabel(label,'Interpreter','tex');
end
