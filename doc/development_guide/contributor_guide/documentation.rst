.. _contributor_documentation:

=======================
 Writing documentation
=======================

Building the documentation
--------------------------

You can use the makefile in the doc directory to build the documentation::

  $ make -C doc/ install-dependencies
  $ make -C doc/ html

We're reusing generated files for speed, use ``make clean`` or ``tox -e docs`` when you want to start from scratch.

.. _writing_documentation_examples:

Writing documentation examples
------------------------------

In examples users read in the documentation (``good.py`` and ``bad.py`` in
``doc/data/messages/``, code in ``doc/user_guide/``), use concepts an elementary school
aged child will be familiar with. Especially avoid ``foo``, ``bar``, ``baz`` and
``foobar``. Test inputs, benchmarks and code in ``pylint/`` use realistic names instead.
