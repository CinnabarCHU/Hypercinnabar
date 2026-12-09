function verify_matlab(manifestPath,outputPath)
% Independent acceptance runs in MATLAB, with no model/provider credentials.
assert(isempty(getenv('OPENAI_API_KEY')) && isempty(getenv('DEEPSEEK_API_KEY')), ...
    'AcycleTest:CredentialBoundary','Provider credentials must not reach MATLAB');
m=jsondecode(fileread(manifestPath)); c=m.cases;
assert(all(isfield(c,{'interpolation','newark','rerun'})), ...
    'AcycleTest:MissingRun','The model did not complete all three scientific runs');
for name={'interpolation','newark','rerun'}
    reported=c.(name{1});
    id=reported.run_id;
    assert(~isempty(regexp(id,'^[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}$','once')), ...
        'AcycleTest:RunId','Invalid reported run ID.');
    r=jsondecode(fileread(fullfile(m.workspace,'.acycle','runs',id,'result.json')));
    assert(strcmp(r.run_id,id) && strcmp(reported.status,'completed') && ...
        strcmp(r.input_sha256,reported.input_sha256),'AcycleTest:ReceiptMismatch', ...
        'The tool result and the saved MATLAB run do not match.');
    assert(strcmp(r.status,'completed') && strcmp(r.result.backend,'matlab'));
    assert(strcmp(r.provenance.matlab_release,'2024b'));
    c.(name{1})=r;
end
i=load(c.interpolation.artifacts.analysis_mat);
expected=[0 0;1 2;2 4;3 6;4 8];
interpolationError=max(abs(i.interpolated-expected),[],'all');
assert(isequal(size(i.interpolated),[5 2]) && interpolationError<1e-12);
assert(strcmp(i.parameters.method,'linear') && i.parameters.dt==1);
assert(~i.summary.extrapolated && ~i.summary.gui_two_endpoint_fallback);

a=load(c.newark.artifacts.analysis_mat);
b=load(c.rerun.artifacts.analysis_mat);
assert(isequal(a.raw,b.raw) && isequal(a.processed,b.processed));
assert(strcmp(c.rerun.parent_run_id,c.newark.run_id));
assert(strcmp(c.newark.input_sha256,c.rerun.input_sha256));
assert(strcmp(c.newark.input_sha256,'1cd82c19c0de98a8c4d6f09d3af1fdb3ff2e07fe93c3ee241102dd75e4b65ac2'));
assert(strcmp(a.parameters.detrend,'linear') && a.parameters.mtm_nw==2 && a.parameters.nfft==16384);
assert(~a.parameters.evolution && strcmp(a.parameters.filter_method,'gaussian'));
assert(isequal(a.parameters.filter_band(:),[.02;.04]));
assert(isequal(b.parameters.filter_band(:),[.02;.05]));
assert(isequaln(rmfield(a.parameters,'filter_band'),rmfield(b.parameters,'filter_band')));
assert(isempty(a.ageModel) && isempty(b.ageModel));
assert(all(isfinite(a.filtered.filtered)) && all(isfinite(b.filtered.filtered)));
assert(all(a.filtered.envelope>=0) && all(b.filtered.envelope>=0));
addpath(fullfile(m.acycle_root,'code','seriesanalysis'));
errors=zeros(1,2); values={a,b};
for k=1:2
    value=values{k}; band=value.parameters.filter_band;
    direct=acycleBandpassFilter(value.processed,struct('method','gaussian', ...
        'lower_frequency',band(1),'upper_frequency',band(2)));
    errors(k)=max(abs(direct.filtered-value.filtered.filtered));
    assert(errors(k)<=1e-12*max(1,max(abs(direct.filtered))));
    assert(max(abs(direct.envelope-value.filtered.envelope))<=1e-12*max(1,max(direct.envelope)));
end
assert(max(abs(a.filtered.filtered-b.filtered.filtered))>1e-10, ...
    'AcycleTest:NoChange','Changing the band must change the output');
pngs={c.interpolation.artifacts.diagnostic_png,c.newark.artifacts.filter_png,c.rerun.artifacts.filter_png};
for k=1:numel(pngs)
    info=imfinfo(pngs{k});
    assert(info.Width>=100 && info.Height>=100 && strcmp(info.Format,'png'));
end
% Additional mathematical calibration checks the filter against its declared
% pass band, using exact FFT-bin sinusoids, rather than only comparing wrappers.
x=(0:1023)'; pass=sin(2*pi*(32/1024)*x); stop=sin(2*pi*(160/1024)*x);
cal=acycleBandpassFilter([x,pass+stop],struct('method','gaussian', ...
    'lower_frequency',24/1024,'upper_frequency',40/1024));
interior=129:896; % Exclude the Gaussian zero-padding boundary response.
passGain=2/numel(interior)*(pass(interior)'*cal.filtered(interior));
stopGain=2/numel(interior)*(stop(interior)'*cal.filtered(interior));
assert(passGain>.95 && abs(stopGain)<1e-6);
result=struct('status','passed','matlab_release',version('-release'), ...
    'scientific_runs_verified',3,'interpolation_max_abs_error',interpolationError, ...
    'filter_wrapper_vs_direct_max_abs_error',errors, ...
    'filter_calibration_pass_gain',passGain,'filter_calibration_stop_gain',stopGain, ...
    'newark_input_rows',size(a.raw,1),'newark_processed_rows',size(a.processed,1), ...
    'same_frozen_input',true,'unchanged_other_effective_parameters',true, ...
    'original_result_retained',true,'png_files_verified',3, ...
    'scientific_scope','Specified numerical tests; no age model or astronomical interpretation');
if isfield(m,'origin'), result.origin=m.origin; end
fid=fopen(outputPath,'w'); assert(fid>=0); cleanup=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s\n',jsonencode(result,'PrettyPrint',true));
disp('MATLAB numerical acceptance passed.');
end
