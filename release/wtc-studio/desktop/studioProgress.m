function view=studioProgress(total)
% Non-activating progress window owned by the MATLAB JVM. The right column
% stays over Acycle, so neither a parameter form nor a bar covers the chat.
% All calls modifying visible Swing components run on the event thread.
if ~usejava('awt')
    view=struct('update',@(~)[], 'close',@()[]);
    return
end
win=javaObjectEDT('javax.swing.JWindow');
try
    javaMethodEDT('setFocusableWindowState',win,false);
    javaMethodEDT('setAutoRequestFocus',win,false);
    javaMethodEDT('setAlwaysOnTop',win,true);
    panel=javaObjectEDT('javax.swing.JPanel');
    javaMethodEDT('setLayout',panel,javaObjectEDT('java.awt.BorderLayout',int32(0),int32(10)));
    border=javaObjectEDT('javax.swing.border.EmptyBorder',int32(16),int32(20),int32(16),int32(20));
    javaMethodEDT('setBorder',panel,border);
    label=javaObjectEDT('javax.swing.JLabel','Monte Carlo significance');
    gauge=javaObjectEDT('javax.swing.JProgressBar',int32(0),int32(total));
    javaMethodEDT('setStringPainted',gauge,true);
    javaMethodEDT('add',panel,'North',label);
    javaMethodEDT('add',panel,'Center',gauge);
    javaMethodEDT('setContentPane',win,panel);
    [box,small]=studioColumn();
    w=round(box(3)*.82);h=106-14*small;
    javaMethodEDT('setSize',win,int32(w),int32(h));
    screen=java.awt.Toolkit.getDefaultToolkit();
    dim=screen.getScreenSize();
    x=max(0,min(double(dim.width)-w,box(1)-1+(box(3)-w)/2));
    y=max(0,(double(dim.height)-h)/2);
    javaMethodEDT('setLocation',win,int32(round(x)),int32(round(y)));
    update(0);
    javaMethodEDT('setVisible',win,true);
    view=struct('update',@update,'close',@closeWindow);
catch err
    closeWindow();
    rethrow(err)
end

    function update(count)
        javaMethodEDT('setText',label,sprintf('Monte Carlo significance     %d / %d',count,total));
        javaMethodEDT('setValue',gauge,int32(count));
    end
    function closeWindow()
        javaMethodEDT('dispose',win);
    end
end
