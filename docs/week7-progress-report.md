# Week 7 Progress Report

**Student:** Michael Schemer  
**Course:** DSCI 598 — Capstone Project  
**Project:** Meeting-to-Action Assistant

## Project Progress

This week I completed the primary implementation of my Meeting-to-Action Assistant. My focus shifted from transcript extraction and historical retrieval to completing the functionality necessary for a usable desktop application.

I implemented action-item lifecycle management, including the ability to complete and reopen actions, record completion timestamps, maintain status history, and add optional notes. I also added filtering by status, owner, source meeting, and deadline, along with the ability to search action descriptions.

The application continues to use Python, PySide6, SQLite, and a locally hosted Qwen3.5-4B model through llama.cpp. All Week 7 implementation changes have been merged into the main GitHub branch through pull request #6.

## Challenges and Resolutions

One of my primary challenges involved managing the startup and shutdown of the local language model. I implemented asynchronous process management and progress notifications to maintain application responsiveness.

During initial desktop testing, I encountered a port availability error and a shutdown notification that disappeared prematurely. I revised the socket reuse and notification handling. Subsequent shutdown behavior was clean, although the notification remained visible only briefly.

Another challenge involved preserving previously completed action items when a meeting is reprocessed. I implemented a conservative reconciliation strategy that prevents status information from being incorrectly transferred to a different commitment.

## Skills and Resources

This week expanded my understanding of asynchronous desktop application development, process lifecycle management, SQLite transactions, and persistent application state.

Relevant technical resources include:

- PySide6 documentation: https://doc.qt.io/qtforpython-6/
- Python SQLite documentation: https://docs.python.org/3/library/sqlite3.html
- llama.cpp repository: https://github.com/ggml-org/llama.cpp

## Individual Contribution

As previously clarified by the instructor, this capstone is an individual project. I am responsible for its implementation, testing, evaluation, documentation, and final submission. Team participation and contribution requirements are therefore not applicable.

## Testing and Evaluation

The initial Week 7 regression test run resulted in 75 passing tests in 1.22 seconds. Python compilation also completed successfully. These results preceded the final shutdown correction.

My previously established semantic F1 score remains 1.000 on the four-transcript development benchmark. I did not attempt to improve that score this week because my focus was completing application functionality.

Since this project is not a Kaggle competition, there is no competition score to report. I did not develop additional notebooks this week.

**Project resources:**

- GitHub repository: https://github.com/mschemerii/meeting-to-action-assistant
- Week 7 pull request: https://github.com/mschemerii/meeting-to-action-assistant/pull/6
- Research notebooks: https://github.com/mschemerii/meeting-to-action-assistant/tree/main/notebooks

## Goals for Week 8

With primary development complete, Week 8 will focus on comprehensive testing and evaluation. This includes held-out transcript testing, historical retrieval evaluation, database persistence, application lifecycle testing, performance measurements, and final defect correction.

My objective is to deliver a functional, thoroughly evaluated, and documented application by December 13, 2026.
