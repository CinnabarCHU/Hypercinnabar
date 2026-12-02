function fig = start_acycle()
% Open this add-on's workspace and refresh its private live-GUI connection.
root = fileparts(mfilename('fullpath'));
settings = jsondecode(fileread(fullfile(root,'state','settings.json')));
assert(strcmp(settings.root,root),'Acycle:Addon:Moved', ...
    'The add-on moved. Remove its old plugin registration and configure it again.');
required = {'pmtm','hilbert','norminv','imshow','improfile'};
missing = required(cellfun(@(name)exist(name,'file')==0,required));
if ~isempty(missing)
    error('Acycle:Addon:Toolboxes','Missing functions: %s. See the toolbox requirements in README.zh-CN.md.',strjoin(missing,', '));
end
addpath(fullfile(root,'runtime','acycle'));
setup_acycle();
setenv('ACYCLE_LOG_DIR',fullfile(root,'state','journals'));
fig = ac(settings.workspace);
session = acgui.share(fig);
connection = struct('protocol',1,'guiSession',session,'workspace',settings.workspace);
file = fullfile(root,'state','connection.json');
accore.io('writeText',[file,'.tmp'],jsonencode(connection),'UTF-8');
movefile([file,'.tmp'],file,'f');
fprintf('\nAcycle is connected. Keep this MATLAB window open for GUI tools.\n');
fprintf('In DeepSeek Harness choose the Acycle MATLAB agent.\n');
end
