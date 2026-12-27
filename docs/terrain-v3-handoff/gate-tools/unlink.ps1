# removes the junctions of s3/code, never following them
$T='$S\seams\next\u1-gate\code'
$todo=New-Object System.Collections.Stack; $todo.Push($T); $n=0
while($todo.Count){foreach($d in [IO.Directory]::GetDirectories($todo.Pop())){if([IO.File]::GetAttributes($d) -band [IO.FileAttributes]::ReparsePoint){[IO.Directory]::Delete($d);$n++}else{$todo.Push($d)}}}
"junctions removed: $n"
