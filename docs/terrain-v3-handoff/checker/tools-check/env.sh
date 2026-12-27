source $S/seams/build/gate/tools/env.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
X=$S/seams/next/s1c-check
P(){ (cd $X/tools && PYTHONPATH="$X/tools;$X/N/pipeline;$S/perf/batch1/repair2/runner" $PY "$@"); }
