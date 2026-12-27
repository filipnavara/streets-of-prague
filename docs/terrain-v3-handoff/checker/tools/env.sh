source $S/seams/build/gate/tools/env.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
X=$S/seams/next/s1c
P(){ (cd $X/tools && PYTHONPATH="$X/tools;$X/repo/pipeline;$S/perf/batch1/repair2/runner" $PY "$@"); }
