function check_spectral_moments(kit)
% Verify both historical public names, scientific contracts and journal IDs.
root = fullfile(kit,'menu');
before = pwd;
restore = onCleanup(@() cd(before)); %#ok<NASGU>
cd(root);
addpath(root);
setup_migration();
t = (0:127)';
data = [t, sin(2*pi*t/13) + 0.25*cos(2*pi*t/7)];
options = struct('window_length',32,'step_length',4,'zero_padding_factor',2,'edge_padding','none');
[current,id] = acmaster.SpectralMoments.analyzer(struct('data',data,'options',options));
assert(size(current.result,2)==3 && all(isfinite(current.result),'all'));
assert(contains(fileread(id),'SpectralMoments-v3.1.1+dcba427/analyzer'));
assert(isequaln(current,aclog.replay(id)));
p = struct('data',data,'window',32,'step',4,'pad',2,'srmean',0,'smoothmodel','poly','padedge',1);
[old,id] = acmaster.spectralmoments.analyzer(p);
assert(~isempty(old.Bw) && numel(old.Bw)==numel(old.depth));
assert(contains(fileread(id),'spectralmoments-v3.1.1+dcba427/analyzer'));
assert(isequaln(old,aclog.replay(id)));
disp('Both master spectral moment contracts and both historical replay IDs passed.');
end
