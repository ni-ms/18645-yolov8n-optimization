# YOLOv8n team video

1,318 spoken words. At 135 words per minute the estimated duration is 9 min 46 s. Confirm the duration in rehearsal.

## Slide 1 · Junhao · Title

Hello. We are Junhao Yan, Nikhil Sharma and Haining Tang. Our project is the forward pass of the YOLOv8n object detector on ece006. On one core it now runs at 27.8 flops per cycle, and the peak of the machine is 32. Each of us will show the part we are most proud of.

## Slide 2 · Junhao · The yardstick

First, the yardstick. A core has two FMA units, each works on eight floats, and one FMA is two flops. So the peak is 32 flops per cycle. One 640 by 640 image is 8.74 billion flops, so at peak one core needs 273 million cycles. We disabled Winograd and layer fusion in OpenCV 4.12 to compare direct convolution. Its measured time corresponds to about 871 million cycles at our measured clock: that is 10 flops per cycle. Our mid-project kernels reached 24.1. The final version reaches 27.8 on the whole network, with activation, pooling and memory included.

## Slide 3 · Junhao · Convolution row kernel

Almost all flops are in the convolutions. An FMA takes five cycles, and a core can start two of them every cycle, so ten sums must be in flight all the time. That fixes our tile: five pixels times sixteen output channels, which is ten vector sums. At mid-project we called this kernel once per tile, and each call cost 39 cycles. Now the loop over a whole output row is inside the assembly. Alone, with its data in L1, the kernel reaches 30.4 to 31.6 flops per cycle.

## Slide 4 · Junhao · SiLU kernel

The second kernel is the activation, SiLU. Our useful convolution FLOP count excludes the activation, but it follows 57 of the 63 convolutions, so its cycles count. Inside the old tile it cost 25 cycles per vector; as a kernel of its own, on eight vectors at once, 11.7. Then came the part I like most. The eight vectors ran in step, so instructions that can use only one port arrived eight in a row, and the other port waited. We changed only the order: each vector runs a few instructions behind the one before. This is software pipelining. The results are the same bits, and the kernel takes 10.2 cycles. The counters show what limits it now: its 17 loads per vector. Nikhil continues with the 1 by 1 convolution.

## Slide 5 · Nikhil · 1x1 convolution: two designs

My standalone tile computes six output channels by sixteen positions. Two input vectors feed twelve accumulators, and the complete primary convolution reaches about 91 percent of single-core peak. In the network the tile packs its input and converts its output back to the eight-channel layout. Our one-tap row kernel puts channels in the SIMD lanes and reads the tensor directly. Across the same 22 layers the tile took 62.7 million cycles and the row kernel took 54.2. In a separate OpenMP test, splitting spatial positions and output channels took the primary layer from 528 microseconds to 71 on twenty threads. The next slide shows how the network picks its kernels.

## Slide 6 · Nikhil · The kernel is chosen per layer by timing

We did not want to decide such things by opinion. Five or six pixels per tile, prefetch or not: we tried each setting on the whole network, and all of them landed between 330 and 335 million cycles. No setting wins in every layer. So when the program starts, every layer times its own candidates on a real image, between 7 and 18 of them, and keeps the fastest. The answer is mixed: five-wide tiles in 43 layers, six-wide in 19, and prefetch in only 16. The team measured the per-layer choice together with the arena, so the full-image result includes both changes.

## Slide 7 · Nikhil · Upsample fused into the 1x1 convolution

The fusion we like most is the upsample. The network has two; each doubles a tensor and feeds a 1 by 1 convolution. First we removed the copy: the convolution reads the small tensor directly. Then we noticed that the four outputs of a two by two block read the same input pixel, so part of their sums is the same number four times. We compute that part once per block. The outputs are the same bits, and these two layers execute half the flops. Their cycles went from 17.1 million to 12.3, and then to 6.9. Haining continues with memory and pooling.

## Slide 8 · Haining · Layout, views and the arena

Thanks, Nikhil. I am Haining. My part is everything that moves data. We use one layout everywhere: the eight channels of a pixel are one aligned vector, so no layer converts anything. Concatenation and split are only views. Sixteen concatenations and eight splits allocate nothing, because every layer writes straight into its own channel range. And all 49 buffers lie in one arena, placed by lifetime: 14.7 megabytes instead of 75. A layer then writes into lines that are still in the cache, which saved six million cycles per image.

## Slide 9 · Haining · Max-pool row kernel

The network has three five by five max-pools in a row. A maximum over five needs only three max instructions per pixel, because neighbours share their partial results; rows and columns together need six. This instruction runs on one port only, so its peak is one per cycle. Our mid-project kernel reached 0.38, because it passed every value through scratch arrays. The new row kernel, which Junhao and I wrote together, keeps the running values of a row in registers. Alone, it executes 1.00 max per cycle: exactly the peak of its port.

## Slide 10 · Haining · The store-buffer finding

Then we fused the three pools into one pass, so that a row goes through all three while it is still in L1. In the network this was hardly faster: 0.36 per cycle. The counters showed why: the store buffer was full in 62 percent of the cycles. The results go to new memory, and a store to a line that is not in the cache must wait for that line, one after the other. The fix is one instruction: when a pool starts a row, it requests the output row of its next call. Now the store buffer is full in 8 percent of the cycles, and the pools take 190 thousand cycles instead of 346. That saves about 0.05 percent of the image’s 309 million cycles. Back to Junhao.

## Slide 11 · Junhao · Parallelization

Inside one image every layer needs the layer before it, so we parallelize inside each layer. The threads are created once, each pinned to its own core, and between layers they spin: no lock, no system call. The output is split into contiguous ranges of row and channel-group pairs. We measured the alternatives: a shared queue was slower, work stealing brought nothing, and no convolution wanted fewer threads. On the ten cores of one socket each core still delivers 26.4 flops per cycle, against 27.7 alone: 9.53 times fewer elapsed core cycles. Time per image fell from 93.3 to 12.6 milliseconds, a 7.4 times speedup. Two physical cores were occupied. With the remaining 18 cores on both sockets an image takes 8.1 milliseconds.

## Slide 12 · Junhao · Performance against the baseline

This is the result against the baseline, per core. OpenCV with the same algorithm delivers 10 flops per cycle on one core and 6.6 per core on ten; with both sockets it becomes slower. Our code delivers 27.8 on one core, 26.4 per core on ten, and 22.7 on eighteen. In time: one image takes 93 milliseconds on one core, where OpenCV takes 262, and 12.6 on ten cores against 51. The smaller input, 320 by 320, shows the same picture. Across tested configurations, final outputs agreed with the mid-project code within ten to the minus five times the largest output value. The team had previously checked that reference against OpenCV.

## Slide 13 · Junhao · What is left

What is left? We ran every layer three times: as in the network, again when all its data is warm, and again without SiLU. Of the cycles above peak, about half are SiLU and half are the convolution itself. Cold data is only three million. So the next steps are a SiLU with fewer loads, and the tile ends of the small layers; the small cold-data cost leaves little room for further fusion aimed only at cold reads. Thank you for watching.
