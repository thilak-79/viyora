@echo off
cd /d "%~dp0"
echo == Module 5 tests ==
python -m pytest -q backend\tests\test_enrich.py backend\tests\test_module5_service.py || exit /b 1
python -m pytest -q evaluation\tests || exit /b 1
python -m pytest -q tools\tests || exit /b 1
echo == Sample run (SYNTHETIC data, not results) ==
pushd evaluation
python run_all.py --data data\sample --out results || (popd & exit /b 1)
popd
echo ALL CHECKS PASSED
