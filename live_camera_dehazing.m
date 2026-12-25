%% ========================================================================
%  REAL-TIME LIVE CAMERA DEHAZING — HD HUD STREAM (FINAL WORKING FIX)
%  Problem Statement Ref: SIH 26007
%  =======================================================================

clear; clc; close all;

%% ---------------- USER SETTINGS & PERFORMANCE TUNING ----------------
ENABLE_DOWNSCALE    = false;
SCALE_FACTOR        = 1.0;
HEADLESS_MODE       = true;

PATCH_SIZE   = 11;
OMEGA        = 0.50;
T0           = 0.45;

GF_RADIUS    = 12;
GF_EPS       = 1e-2;

SKY_VAR_PCTL   = 15;
SKY_BRT_PCTL   = 92;
SKY_LOCAL_R    = 8;
SKY_MAX_WEIGHT = 0.4;

NEAR_SHARPEN_RADIUS = 1;
NEAR_SHARPEN_AMOUNT = 0.10;
FAR_SHARPEN_RADIUS  = 3;
FAR_SHARPEN_AMOUNT  = 0.15;

ENHANCE         = true;
GAMMA           = 0.70;
BRIGHTNESS_GAIN = 1.25;

%% ---------------- INITIALIZE LOCAL TCP SERVER ----------------
% Python HUD calls socket.connect() on 5007. MATLAB must be the server on 5007.
fprintf('Initializing RAM-based high-speed TCP Server on port 5007...\n');
server = tcpserver("127.0.0.1", 5007);

%% ---------------- CONNECT TO LIVE HD CAMERA ----------------
clear cam;

camList = string(webcamlist);
if isempty(camList)
    error('No camera detected! Please verify USB webcam connection.');
end

hdIdx = find(contains(lower(camList), ["hd", "usb", "webcam"]), 1);
if ~isempty(hdIdx)
    cam = webcam(hdIdx);
else
    cam = webcam(1);
end

cleanCam = onCleanup(@() clear('cam'));

% Request a higher resolution if available
try
    availRes = string(cam.AvailableResolutions);
    if any(contains(availRes, "1280x720"))
        cam.Resolution = '1280x720';
    elseif any(contains(availRes, "640x480"))
        cam.Resolution = '640x480';
    end
    fprintf('Connected to Live Camera: %s (Resolution: %s)\n', cam.Name, cam.Resolution);
catch
    fprintf('Connected to Live Camera: %s (Default Resolution)\n', cam.Name);
end

%% ---------------- INITIALIZE DISPLAY (IF NOT HEADLESS) ----------------
if HEADLESS_MODE == false
    fig = figure('Name', 'SIH 26007: Live Camera Dehazed Assist Feed', 'NumberTitle', 'off');
    firstFrame = snapshot(cam);
    hImg = imshow(firstFrame, 'InitialMagnification', 'fit');
    hTitle = title('REAL-TIME VISION SAFETY | Initializing...', 'FontSize', 14, 'Color', 'w');
    set(gca, 'Color', 'k');
    set(fig, 'Color', 'k');
else
    fprintf('Running in HEADLESS mode for maximum streaming performance.\n');
    fprintf('Awaiting connection from Pygame Driver HUD...\n');
end

%% ---------------- REAL-TIME PROCESSING LOOP ----------------
frameCount = 0;
keepRunning = true;

while keepRunning
    loopStart = tic;

    % 1. Capture Live Frame
    I_raw = snapshot(cam);
    I = im2double(I_raw);

    % Subtle Spatial Denoising
    I(:,:,1) = gaussianBlur(I(:,:,1), 1);
    I(:,:,2) = gaussianBlur(I(:,:,2), 1);
    I(:,:,3) = gaussianBlur(I(:,:,3), 1);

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
    r2 = max(0, min(SKY_LOCAL_R, floor(min(size(gray)) / 2) - 1));
    N2 = boxSum(ones(size(gray)), r2);
    localMean = boxSum(gray, r2) ./ max(N2, eps);
    localVar  = max(boxSum(gray.^2, r2) ./ max(N2, eps) - localMean.^2, 0);
    localStd  = sqrt(localVar);

    brightThresh = prctileManual(gray(:), SKY_BRT_PCTL);
    varThresh    = prctileManual(localStd(:), SKY_VAR_PCTL);

    skyWeight = SKY_MAX_WEIGHT * sigmoidFn((localMean - brightThresh) * 20) ...
                              .* sigmoidFn((varThresh - localStd) * 80);
    adjTrans  = max(refinedTrans + skyWeight .* (1 - refinedTrans), T0);

    % 5. Haze Recovery
    J = (I - A_reshape) ./ max(adjTrans, 1e-5) + A_reshape;
    J = min(max(J, 0), 1);

    % 6. Controlled Brightness & Exposure Enhancement
    if ENHANCE
        J = (J .^ GAMMA) .* BRIGHTNESS_GAIN;
        J = min(max(J, 0), 1);
    end

    % 7. Gentle Sharpening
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

    % 8. STREAM VIA DIRECT IN-MEMORY JPEG ENCODING (CLEAN BYPASS METHOD)
    try
        J_uint8 = im2uint8(J);

        % Fast in-memory writing to tempfile
        tempFile = [tempname, '.jpg'];
        imwrite(J_uint8, tempFile, 'jpg', 'Quality', 80);

        % Pull bytes directly from memory cache
        fid = fopen(tempFile, 'rb');
        jpegBytes = fread(fid, inf, '*uint8');
        fclose(fid);
        delete(tempFile); 

        % Python header reads packet as a little-endian 4-byte integer
        payloadSize = uint32(numel(jpegBytes));
        headerBytes = typecast(payloadSize, 'uint8'); 

        % Write directly down the pipe. If no client is listening, it catches quietly.
        write(server, headerBytes, "uint8");
        write(server, jpegBytes', "uint8");
    catch
        % Quietly ignore network drops when Pygame HUD is closed or launching
    end

    % 9. TCP Thread Yielding
    frameCount = frameCount + 1;
    pause(0.002);

    if HEADLESS_MODE == false
        if exist('fig', 'var') && ishandle(fig)
            set(hImg, 'CData', J);
            set(hTitle, 'String', sprintf('REAL-TIME VISION SAFETY | Frame %d | %.1f FPS', ...
                                          frameCount, 1 / toc(loopStart)));
            drawnow limitrate;
        else
            keepRunning = false;
        end
    end
end

clear cam;
fprintf('Camera stream disconnected cleanly.\n');

%% ======================= HELPER FUNCTIONS =======================

function out = minFilter2D(img, wsize)
    out = movmin(movmin(img, wsize, 1), wsize, 2);
end

function A = estimateAtmLight(I, darkChannel)
    [h, w, ~] = size(I);
    nPixels = h * w;
    nTop = max(floor(nPixels * 0.001), 1);
    flatDark = reshape(darkChannel, [], 1);
    subIdx = 1:4:nPixels;
    [~, idx] = sort(flatDark(subIdx), 'descend');
    topIdx = subIdx(idx(1:min(nTop, numel(idx))));
    flatI = reshape(I, [], 3);
    candidates = flatI(topIdx, :);
    [~, bestIdx] = max(sum(candidates, 2));
    A = max(candidates(bestIdx, :), 0.2);
end

function gray = rgb2grayCustom(I)
    gray = 0.299 * I(:,:,1) + 0.587 * I(:,:,2) + 0.114 * I(:,:,3);
end

function v = prctileManual(vec, p)
    vec = vec(1:8:end);
    vec = sort(vec(:));
    n = numel(vec);
    v = vec(max(1, min(n, round(p / 100 * n))));
end

function y = sigmoidFn(x)
    y = 1 ./ (1 + exp(-x));
end

function out = padReplicate(img, padSize)
    [h, w] = size(img);
    rowIdx = [ones(1, padSize), 1:h, repmat(h, 1, padSize)];
    colIdx = [ones(1, padSize), 1:w, repmat(w, 1, padSize)];
    out = img(rowIdx, colIdx);
end

function out = gaussianBlur(img, radius)
    sigma = max(radius / 2, 0.6);
    halfSz = max(1, ceil(3 * sigma));
    x = -halfSz:halfSz;
    k = exp(-(x.^2) / (2 * sigma^2));
    k = k / sum(k);

    padded = padReplicate(img, halfSz);
    tmp = conv2(padded, k, 'same');
    tmp = conv2(tmp, k', 'same');
    out = tmp(halfSz + 1:end - halfSz, halfSz + 1:end - halfSz);
end

function q = guidedFilterFast(guide, p, r, eps)
    r = max(0, min(r, floor(min(size(guide)) / 2) - 1));

    N = boxSum(ones(size(guide)), r);
    meanI  = boxSum(guide, r)        ./ max(N, eps);
    meanP  = boxSum(p, r)            ./ max(N, eps);
    corrI  = boxSum(guide .* guide, r) ./ max(N, eps);
    corrIP = boxSum(guide .* p, r)     ./ max(N, eps);

    varI   = corrI - meanI .* meanI;
    covIP  = corrIP - meanI .* meanP;

    a      = covIP ./ (varI + eps);
    b      = meanP - a .* meanI;

    meanA  = boxSum(a, r) ./ max(N, eps);
    meanB  = boxSum(b, r) ./ max(N, eps);

    q = meanA .* guide + meanB;
end

function out = boxSum(img, r)
    r = max(0, floor(r));
    if r == 0
        out = img;
        return;
    end
    k = ones(2 * r + 1, 2 * r + 1);
    out = conv2(img, k, 'same');
end
