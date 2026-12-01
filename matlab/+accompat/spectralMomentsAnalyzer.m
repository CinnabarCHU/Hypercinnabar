function [value,id] = spectralMomentsAnalyzer(params,varargin)
% Distinguish the two public parameter contracts on case-insensitive filesystems.
if isfield(params,'options') && ~isfield(params,'window')
    [value,id] = accompat.modernSpectralMoments(params,varargin{:});
else
    [value,id] = accompat.windowedSpectralMoments(params,varargin{:});
end
end
