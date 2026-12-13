function verifyPeriodWindow(f,p)
% Two matching but incorrect automatic limits must never pass this check.
target=log2([p.min_period p.max_period]);
for tag={'AcycleXWTGrid','AcycleWTCGrid'}
    ax=findall(f,'Type','axes','Tag',tag{1});
    assert(isscalar(ax)&&strcmp(ax.YLimMode,'manual')&&...
        max(abs(ax.YLim-target))<1e-8 && strcmp(ax.YDir,'reverse'),...
        'The displayed period range differs from the review settings.');
end
end
