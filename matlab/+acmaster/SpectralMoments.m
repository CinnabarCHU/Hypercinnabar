classdef SpectralMoments
    % Preserve the public acmaster.SpectralMoments.analyzer entry point.
    methods (Static)
        function [value,id] = analyzer(params,varargin)
            [value,id] = accompat.spectralMomentsAnalyzer(params,varargin{:});
        end
        function [value,id] = helper(params,varargin)
            [value,id] = accompat.windowedSpectralDefaults(params,varargin{:});
        end
    end
end
