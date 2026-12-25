%% ========================================================================
%  REAL-TIME LIVE VIDEO DEHAZING — IN-CABIN MINE ASSIST (HIGH FPS RAM OPTIMIZED)
%  Problem Statement Ref: SIH 26007
%  Source: Interactive File Selection (Wall-Clock 1x Speed Synchronized)
%  ========================================================================

clear; clc; close all;

%% ---------------- USER SETTINGS & PERFORMANCE TUNING ----------------
ENABLE_DOWNSCALE    = true;    % Downscales camera frame for higher FPS
SCALE_FACTOR        = 0.40;    % Optimized 40% resolution scale for faster execution
HEADLESS_MODE       = false;%true;    % Disables MATLAB figure drawing to eliminate render lag

PATCH_SIZE   = 9;              % Reduced patch size for faster minimum filtering
OMEGA        = 0.90;
T0           = 0.15;

GF_RADIUS    = 8;              % Reduced guided filter radius for higher FPS
GF_EPS       = 1e-3;

SKY_VAR_PCTL   = 15;
SKY_BRT_PCTL   = 92;
SKY_LOCAL_R    = 8;
SKY_MAX_WEIGHT = 0.6;

NEAR_SHARPEN_RADIUS = 2;
NEAR_SHARPEN_AMOUNT = 0.3;
FAR_SHARPEN_RADIUS  = 5;
FAR_SHARPEN_AMOUNT  = 0.6;

ENHANCE = true;
GAMMA   = 0.80;              % Adjusted gamma to brighten midtones

%% ---------------- INTERACTIVE VIDEO FILE SELECTION ----------------
[fileName, filePath] = uigetfile(...
    {'*.mp4;*.avi;*.mov;*.mkv;*.wmv', 'Supported Video Files (*.mp4, *.avi, *.mov, *.mkv, *.wmv)'; ...
     '*.*', 'All Files (*.*)'}, ...
    'Select Input Video File for Dehazing');

if isequal(fileName, 0)
    error('Video selection was cancelled by the user. Script terminated.');
end

VIDEO_FILE = fullfile(filePath, fileName);

%% ---------------- INITIALIZE LOCAL TCP SERVER ----------------
fprintf('Initializing RAM-based high-speed TCP Server on port 5007...\n');
server = tcpserver("127.0.0.1", 5007);

%% ---------------- CONNECT TO VIDEO SOURCE ----------------
videoObj = VideoReader(VIDEO_FILE);
targetFPS = videoObj.FrameRate;
if isempty(targetFPS) || targetFPS <= 0
    targetFPS = 30; % Default fallback
end

fprintf('Connected to Video Source: %s (Duration: %.2f s | Native FPS: %.2f)\n', ...
        VIDEO_FILE, videoObj.Duration, targetFPS);

cleanVideo = onCleanup(@() clear('videoObj'));

%% ---------------- INITIALIZE DISPLAY (IF NOT HEADLESS) ----------------
if HEADLESS_MODE == false
    fig = figure('Name', 'SIH 26007: Video Dehazed Assist Feed', 'NumberTitle', 'off');
    firstFrame = readFrame(videoObj);
    videoObj.CurrentTime = 0; % Reset video playhead back to beginning
    if ENABLE_DOWNSCALE
        firstFrame = imresize(firstFrame, SCALE_FACTOR);
    end
    hImg = imshow(firstFrame, 'InitialMagnification', 'fit');
    hTitle = title('REAL-TIME VISION SAFETY | Initializing...', 'FontSize', 14, 'Color', 'w');
    set(gca, 'Color', 'k');
    set(fig, 'Color', 'k');
else
    fprintf('Running in HEADLESS mode for maximum streaming performance.\n');
end

%% ---------------- REAL-TIME PROCESSING LOOP ----------------
frameCount   = 0;
currentFrame = 0;
keepRunning  = true;

% Start real-world master clock for exact 1x speed matching
tStart = tic;

while keepRunning
    elapsedRealTime = toc(tStart);
    targetFrame     = floor(elapsedRealTime * targetFPS);
    
    % Fast-forward / Skip frames if processing computation fell behind real-time
    while currentFrame < targetFrame && hasFrame(videoObj)
        readFrame(videoObj);
        currentFrame = currentFrame + 1;
    end
    
    % Loop video automatically when reaching End-Of-File
    if ~hasFrame(videoObj)
        videoObj.CurrentTime = 0;
        currentFrame = 0;
        tStart = tic; % Reset master clock
        continue;
    end
    
    % 1. Read Current Frame for Processing
    I_raw = readFrame(videoObj);
    currentFrame = currentFrame + 1;
    I = im2double(I_raw);
    
    if ENABLE_DOWNSCALE
        I = imresize(I, SCALE_FACTOR);
    end
    if size(I, 3) == 1
        I = repmat(I, 1, 1, 3);
    end

    % 2. Dark Channel & Atmospheric Light Estimation
    darkRaw     = min(I, [], 3);
    darkChannel = minFilter2D(darkRaw, PATCH_SIZE);
    A           = estimateAtmLight(I, darkChannel);
    A_reshape   = reshape(A, 1, 1, 3);

    % 3. Vectorized Transmission Estimation & Guided Filter
    normI        = I ./ max(A_reshape, 1e-5);
    darkNorm     = minFilter2D(min(normI, [], 3), PATCH_SIZE);
    rawTrans     = 1 - OMEGA .* darkNorm;
    gray         = rgb2grayCustom(I);
    refinedTrans = guidedFilterFast(gray, rawTrans, GF_RADIUS, GF_EPS);

    % 4. Sky / Flat Protection
    r2 = min(SKY_LOCAL_R, floor(min(size(gray))/2)-1);
    N2 = boxSum(ones(size(gray)), r2);
    localMean = boxSum(gray, r2) ./ N2;
    localVar  = max(boxSum(gray.^2, r2) ./ N2 - localMean.^2, 0);
    localStd  = sqrt(localVar);

    brightThresh = prctileManual(gray(:), SKY_BRT_PCTL);
    varThresh    = prctileManual(localStd(:), SKY_VAR_PCTL);

    skyWeight = SKY_MAX_WEIGHT * sigmoidFn((localMean - brightThresh)*20) ...
                              .* sigmoidFn((varThresh - localStd)*80);
    adjTrans  = max(refinedTrans + skyWeight .* (1 - refinedTrans), T0);

    % 5. Vectorized Haze Recovery
    J = (I - A_reshape) ./ adjTrans + A_reshape;
    J = min(max(J, 0), 1);

    % 6. Color Correction & Contrast
    if ENHANCE
        J = grayWorldCorrect(J);
        J = globalContrastStretch(J, 0.005, 0.995) .^ GAMMA;
    end

    % 7. Depth-Adaptive Sharpening
    rawDist = 1 - adjTrans;
    loD = prctileManual(rawDist(:), 5);
    hiD = prctileManual(rawDist(:), 95);
    distWeight = min(max((rawDist - loD) / max(hiD - loD, 1e-6), 0), 1);

    Y        = rgb2grayCustom(J);
    YblurN   = gaussianBlur(Y, NEAR_SHARPEN_RADIUS);
    YblurF   = gaussianBlur(Y, FAR_SHARPEN_RADIUS);

    detailNear = Y - YblurN;
    detailFar  = YblurN - YblurF;

    Ysharp = min(max(Y + NEAR_SHARPEN_AMOUNT .* detailNear + ...
                      FAR_SHARPEN_AMOUNT .* distWeight .* detailFar, 0.02), 1);

    ratio = Ysharp ./ max(Y, 0.02);
    J = min(max(J .* ratio, 0), 1);

    % 8. STREAM VIA DIRECT IN-MEMORY PURE-MATLAB BMP ENCODING
    try
        if server.Connected
            J_uint8 = im2uint8(J);
            
            % Generate raw uncompressed BMP binary block directly in RAM
            localBuffer = im2bmpMemory(J_uint8);
            
            % Push 4-byte payload size allocation packet header
            payloadSize = uint32(numel(localBuffer));
            write(server, payloadSize, "uint32");
            write(server, localBuffer, "uint8");
        end
    catch ME
        fprintf('Streaming Error: %s\n', ME.message);
    end
    
    % 9. Wall-Clock Speed Synchronization & TCP Thread Yielding
    frameCount   = frameCount + 1;
    expectedTime = currentFrame / targetFPS;
    actualTime   = toc(tStart);
    delay        = expectedTime - actualTime;
    
    if delay > 0
        pause(delay);
    else
        pause(0.001);
    end
    
    if HEADLESS_MODE == false
      if exist('fig', 'var') && ishandle(fig)
            set(hImg, 'CData', J);
            set(hTitle, 'String', sprintf('REAL-TIME VISION SAFETY | Frame %d | Real-Time Sync', frameCount));
            drawnow limitrate;
        else
            keepRunning = false;
        end
end

 end 

clear videoObj;
fprintf('Video stream completed cleanly.\n');

%% ======================= HELPER FUNCTIONS =======================
function bmpBytes = im2bmpMemory(img)
    [H, W, ~] = size(img);
    rowSizeUnpadded = W * 3;
    paddingAmount = mod(4 - mod(rowSizeUnpadded, 4), 4);
    rowSizePadded = rowSizeUnpadded + paddingAmount;
    
    pixelDataSize = rowSizePadded * H;
    fileSize = 14 + 40 + pixelDataSize;
    
    fileHeader = uint8(zeros(1, 14));
    fileHeader(1:2) = uint8(['B', 'M']);
    fileHeader(3:6) = typecast(uint32(fileSize), 'uint8');
    fileHeader(11:14) = typecast(uint32(54), 'uint8');
    
    dibHeader = uint8(zeros(1, 40));
    dibHeader(1:4) = typecast(uint32(40), 'uint8');
    dibHeader(5:8) = typecast(int32(W), 'uint8');
    dibHeader(9:12) = typecast(int32(H), 'uint8');
    dibHeader(13:14) = typecast(uint16(1), 'uint8');
    dibHeader(15:16) = typecast(uint16(24), 'uint8');
    dibHeader(21:24) = typecast(uint32(pixelDataSize), 'uint8');
    
    bgrImg = flipud(img(:, :, [3, 2, 1]));
    
    if paddingAmount == 0
        pixelBytes = permute(bgrImg, [3, 2, 1]);
        pixelBytes = pixelBytes(:)';
    else
        pixelBytes = uint8(zeros(rowSizePadded, H));
        rowPixels = permute(bgrImg, [3, 2, 1]);
        pixelBytes(1:rowSizeUnpadded, :) = reshape(rowPixels, rowSizeUnpadded, H);
        pixelBytes = pixelBytes(:)';
    end
    bmpBytes = [fileHeader, dibHeader, pixelBytes];
end

function out = minFilter2D(img, wsize)
    out = movmin(movmin(img, wsize, 1), wsize, 2);
end

function A = estimateAtmLight(I, darkChannel)
    [h,w,~] = size(I);
    nPixels = h*w;
    nTop = max(floor(nPixels*0.001), 1);
    flatDark = reshape(darkChannel, [], 1);
    subIdx = 1:4:nPixels;
    [~, idx] = sort(flatDark(subIdx), 'descend');
    topIdx   = subIdx(idx(1:min(nTop, numel(idx))));
    flatI    = reshape(I, [], 3);
    candidates = flatI(topIdx, :);
    [~, bestIdx] = max(sum(candidates, 2));
    A = max(candidates(bestIdx, :), 0.2);
end

function gray = rgb2grayCustom(I)
    gray = 0.299*I(:,:,1) + 0.587*I(:,:,2) + 0.114*I(:,:,3);
end

function v = prctileManual(vec, p)
    vec = vec(1:8:end);
    vec = sort(vec(:));
    n = numel(vec);
    v = vec(max(1, min(n, round(p/100*n))));
end

function y = sigmoidFn(x)
    y = 1 ./ (1 + exp(-x));
end

function out = grayWorldCorrect(img)
    m = squeeze(mean(mean(img,1),2));
    target = mean(m);
    scale = min(max(target ./ max(m, 1e-6), 0.5), 2.0);
    out = min(max(img .* reshape(scale, 1, 1, 3), 0), 1);
end

function out = globalContrastStretch(img, lowP, highP)
    lum = rgb2grayCustom(img);
    vals = sort(lum(1:8:end));
    n = numel(vals);
    lo = vals(max(1, round(lowP*n)));
    hi = vals(min(n, round(highP*n)));
    if hi <= lo, hi = lo + eps; end
    out = min(max((img - lo) / (hi - lo), 0), 1);
end

function out = padReplicate(img, padSize)
    [h,w] = size(img);
    rowIdx = [ones(1,padSize), 1:h, repmat(h,1,padSize)];
    colIdx = [ones(1,padSize), 1:w, repmat(w,1,padSize)];
    out = img(rowIdx, colIdx);
end

function out = gaussianBlur(img, radius)
    sigma = max(radius/2, 0.6);
    halfSz = max(1, ceil(3*sigma));
    x = -halfSz:halfSz;
    k = exp(-(x.^2)/(2*sigma^2));
    k = k / sum(k);
    padded = padReplicate(img, halfSz);
    tmp = conv2(padded, k, 'same');
    tmp = conv2(tmp, k', 'same');
    out = tmp(halfSz+1:end-halfSz, halfSz+1:end-halfSz);
end

function q = guidedFilterFast(guide, p, r, eps)
    r = min(r, floor(min(size(guide))/2) - 1);
    N = boxSum(ones(size(guide)), r);
    meanI  = boxSum(guide, r)        ./ N;
    meanP  = boxSum(p, r)            ./ N;
    corrI  = boxSum(guide.*guide, r) ./ N;
    corrIP = boxSum(guide.*p, r)     ./ N;
    varI   = corrI - meanI.*meanI;
    covIP  = covIP_calc(corrIP, meanI, meanP);
    a      = covIP ./ (varI + eps);
    b      = meanP - a.*meanI;
    meanA  = boxSum(a, r) ./ N;
    meanB  = boxSum(b, r) ./ N;
    q = meanA.*guide + meanB;
end

function covIP = covIP_calc(corrIP, meanI, meanP)
    covIP = corrIP - meanI.*meanP;
end

function out = boxSum(img, r)
    [h,w] = size(img);
    out = zeros(h,w);
    imCum = cumsum(img,1);
    out(1:r+1,:)   = imCum(1+r:2*r+1,:);
    out(r+2:h-r,:) = imCum(2*r+2:h,:) - imCum(1:h-2*r-1,:);
    out(h-r+1:h,:) = repmat(imCum(h,:),[r,1]) - imCum(h-2*r:h-r-1,:);
    imCum = cumsum(out,2);
    out(:,1:r+1)   = imCum(:,1+r:2*r+1);
    out(:,r+2:w-r) = imCum(:,2*r+2:w) - imCum(:,1:w-2*r-1);
    out(:,w-r+1:w) = repmat(imCum(:,w),[1,r]) - imCum(:,w-2*r:w-r-1);
end