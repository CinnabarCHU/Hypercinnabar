function writeStudioPreview(f,path,p)
% The 720p macOS offscreen renderer can drop tiles from a large raster.
% Never send that raster to the chat. For the small desktop, first use a
% frame from the actual figure. The SVG export is a separate vector file.
[~,small]=studioColumn();
if small && strcmp(f.Visible,'on')
    drawnow;
    try
        frame=getframe(f);
        if complete(frame.cdata,p)
            imwrite(frame.cdata,path);
            if complete(imread(path),p)
                disp('Preview: verified two complete spectra in live figure capture.');
                return
            end
        end
    catch
        disp('Live figure capture unavailable. Trying a checked PNG print.');
    end
end
if small,opts={'-r0','-r96','-r150'};else,opts={'-r150','-r0'};end
for k=1:numel(opts)
    print(f,path,'-dpng',opts{k});
    if complete(imread(path),p)
        fprintf('Preview: verified complete spectra in %s render.\n',opts{k});
        return
    end
end
error('Stopped before delivering an incomplete MATLAB spectrum image.');
end

function ok=complete(img,p)
ok=false;
if size(img,3)~=3 || size(img,1)<360 || size(img,2)<280,return;end
if ~p.plot_series||~any(strcmp(p.palette,{'turbo','parula'})),ok=true;return;end
% Test the two heatmaps separately and across their entire time range.
% Black contours alone cannot satisfy this check if the image layer is lost.
colour=max(img,[],3)-min(img,[],3)>25;
[h,w]=size(colour);
edges=round(w*linspace(.14,.87,9));
for y=[.398 .078]
    rows=round(h*(1-y-.224)):round(h*(1-y-.026));
    for i=1:8
        block=colour(rows,edges(i):edges(i+1));
        if nnz(block)<.5*numel(block),return;end
    end
end
ok=true;
end
