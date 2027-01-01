#!/bin/sh
# sh finish.sh <frames dir> <rate of the frames> <out prefix>   (frames f_%04d.png from 0)
GL="split[a][b];[b]curves=all='0/0 0.62/0 1/1',gblur=sigma=22[g];[a][g]blend=all_mode=screen:all_opacity=0.30,format=yuv420p,fade=t=out:st=59.15:d=0.45"
AU="loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000,apad=whole_dur=59.6"
ffmpeg -v error -y -framerate $2 -i "$1/f_%04d.png" -i audio/muhsin.mp3 -filter_complex "[0:v]format=gbrp,$GL[v];[1:a]$AU[x]" -map "[v]" -map "[x]" -r 30 -t 59.6 -c:v libx264 -crf 15 -preset slow -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 192k -movflags +faststart "$3.mp4"
ffmpeg -v error -y -i "$3.mp4" -vf "ass=audio/altyazi.ass" -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -c:a copy -movflags +faststart "$3_altyazili.mp4"
ffprobe -v error -show_entries stream=codec_type,width,height,nb_frames -show_entries format=duration -of csv=p=0 "$3.mp4"
