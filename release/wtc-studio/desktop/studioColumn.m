function [box,small]=studioColumn()
% macOS display pixels. Figure OuterPosition has a 1-based bottom-left origin.
small=strcmp(getenv('STUDIO_WIDTH'),'1280');
if small,box=[795 11 480 680];else,box=[1191 17 722 1032];end
end
