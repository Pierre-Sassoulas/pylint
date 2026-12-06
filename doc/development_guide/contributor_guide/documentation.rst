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

.. _regenerating_generated_files:

Regenerating generated files
----------------------------

Some files are generated from the code but committed:
``doc/user_guide/configuration/all-options.rst``,
``doc/user_guide/messages/messages_overview.rst``,
``doc/user_guide/checkers/features.rst`` and ``doc/user_guide/checkers/extensions.rst``.
Commit them again when you change an option, a message or a checker. When a rebase gives
a conflict in one of them, regenerate it instead of resolving the conflict by hand. You
do not need a full build for that. Run this from the root of the repository:

.. code-block:: python

    import sys

    sys.path.insert(0, "doc/exts")
    import pylint_extensions
    import pylint_features
    import pylint_messages
    import pylint_options

    pylint_options.build_options_page(None)
    pylint_messages.build_messages_pages(None)
    pylint_features.builder_inited(None)
    pylint_extensions.builder_inited(None)

Then check that no conflict marker is left with ``git grep -nE '^(<<<<<<<|>>>>>>>)'``.
Do not change the working tree while a build runs: the build regenerates these files from
whatever is on disk at that moment.

.. _writing_documentation_examples:

Writing documentation examples
------------------------------

In examples users read in the documentation (``good.py`` and ``bad.py`` in
``doc/data/messages/``, code in ``doc/user_guide/``), use concepts an elementary school
aged child will be familiar with. Especially avoid ``foo``, ``bar``, ``baz`` and
``foobar``. Test inputs, benchmarks and code in ``pylint/`` use realistic names instead.
