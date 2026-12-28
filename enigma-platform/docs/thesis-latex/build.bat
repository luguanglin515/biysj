@echo off
rem 编译论文：先跑两遍 xelatex 生成目录与交叉引用
setlocal
cd /d %~dp0
set "PATH=D:\texlive\bin\windows;%PATH%"

xelatex -interaction=nonstopmode -file-line-error main.tex
if errorlevel 1 goto :err
xelatex -interaction=nonstopmode -file-line-error main.tex
if errorlevel 1 goto :err

echo.
echo 编译完成：main.pdf
goto :eof

:err
echo.
echo 编译失败，请查看 main.log 中的 “!” 开头的行
exit /b 1
