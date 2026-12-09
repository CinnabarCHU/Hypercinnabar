function check_source_path(runtime, alias)
% Check the released function before sending any model requests.
restore = path; cleanup = onCleanup(@()path(restore)); %#ok<NASGU>
suffix = fullfile('menu','upstream','master','code','seriesanalysis');
physicalDir = fullfile(runtime,suffix); aliasDir = fullfile(alias,suffix);
physicalFile = fullfile(physicalDir,'interpolate.m');
addpath(aliasDir,'-begin');
viaAlias = which('interpolate');
fprintf('interpolate via symlink: matches alias = %d, matches release path = %d\n', ...
    strcmp(viaAlias,fullfile(aliasDir,'interpolate.m')),strcmp(viaAlias,physicalFile));
found = java.io.File(viaAlias);
assert(strcmp(char(found.getCanonicalPath()),physicalFile), ...
    'AcycleTest:UnexpectedSource','The alias resolved to a different source file.');
path(restore);
addpath(physicalDir,'-begin');
assert(strcmp(which('interpolate'),physicalFile), ...
    'AcycleTest:PhysicalSource','The physical Acycle file must win function resolution.');
disp('The physical Acycle function passes the original exact-path check.');
end
