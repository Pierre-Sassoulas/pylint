.. _contributor_documentation:

=======================
 Writing documentation
=======================

Building the documentation
--------------------------

You can use the makefile in the doc directory to build the documentation::

  $ make -C doc/ install-dependencies
  $ make -C doc/ html

We reuse generated files for speed. Use ``make clean`` or ``tox -e docs`` when you want
to start from scratch.
