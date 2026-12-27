source $S/seams/build/gate/tools/env.sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
R=$S/seams/next/s1c/repair
P(){ (cd $R/tools && PYTHONPATH="$R/tools;$R/N/pipeline;$S/perf/batch1/repair2/runner" $PY "$@"); }
