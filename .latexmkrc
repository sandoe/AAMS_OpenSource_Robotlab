# AAMS Open-Source Robotlab — Shared LaTeXmk configuration for VS Code LaTeX Workshop
use Cwd qw(abs_path);
use File::Basename qw(dirname);

my $dir = abs_path('.');
for (1..6) {
    if (-d "$dir/_shared/latex") {
        ensure_path('TEXINPUTS', "$dir/_shared/latex//");
        last;
    }
    my $parent = dirname($dir);
    last if $parent eq $dir;
    $dir = $parent;
}

$pdf_mode = 1;
$pdflatex = 'pdflatex -interaction=nonstopmode -halt-on-error -synctex=1 %O %S';
