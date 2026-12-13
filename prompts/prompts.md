# prompts

## planning

- This is my assignment, prepare a step by step plan from scratch to deploy

- Analyze the current project status and plan what is left to do. Read the instruction and the grading sheet carefully and meet all the criteria. If there is a difficult feature to implement, ask me before planning it.

- How much work is left?

- Is implementing threads lock necessary? Read the instruction and determine wheather i should implement locks, eexplain edge cases that may be useful to have locks implemented

## study

- Look at the current state, help me properly structure kafka listener and producer with relevant topic. I really need to take small steps

- Be my teacher: explain each step with its context, I want to learn and be able to defend every line

- Explain this raw frame byte by byte: b'\x02REGISTER#WS1#Park\x03\x14'

- I dont understand why would i need to check if there is just one bite each time i receive a message

- Explain LRC

- Visualize in a real world situation where each part of the software would live, how they communicate and what triggers what, the whole flow

- How to call the action when the monitor asks central if it has anything for it?

- What does the lock really do in our screnario? I know how locks works but I can't run into problems while teesting without it? I don't see the usage of it. What can go wrong without it?

- When there is a leak, when should it be applied in cental? Should the central talk to the sqlite imidieelty or save it in local memory?

## defense and lab setup

- What is the flow when defending the project? Explain how will it look like step by step. I want to be ready when the professor comes

- At the defense I will have to use the lab computers, how will I do that? What will the setup be? I have already tried running kafka with docker locally on the windows lab comuter and it works

## monitor

- Rewrite the monitor to use two threads and get rid of the sleep function - replace it by the timer. The sleep(1) needs to be gone and there has to be one thread for the engine and one for the central.

## central

- Create an index.html admin panel and create a very primitive api to talk to central directly

- I want a simple index.html that visualizes the stations and lets me trigger actions, no endpoints, a very simple mechanism

- Finish the index.html so it is handy and useful, make it even show the logs. I want to see all of the logs

- How to auto register any new watering station. New stations are started on one computer and field operators on another one, and every new station should be registered automatically. That means that there might be endless registered stations? Is that right? Should I instatly call sqlite to register new station?

## field operator

- Add a terminal menu to the field operator, e.g. pressing 1 starts watering

- Implement timeouts to field operator

## watering station

- I want to start a station and observe its logs inside docker

- If you request watering while the engine is down you will wait forever

- Add a second watering station predefined in the docker compose

## debugging

- Something is not right, look at central.py, there must be errors. I cant get it together and i don't see any underlines in vs

- Look for the error [docker build command error]

- Flow and volume show undefined in the panel

## deployment

- There has been an issue with railway, I am unable to create an account, we have to go with aws instead. Check that starting each program in the console aligns with the requirements and provide me with starting commands to start each module

- Give me instructions to set up the ec2 instance

- Set up the github secrets for automatic deploy

- Set up github actions for automatic redeploy on aws

- Create all of the necessary docker files. makee sure starting from terminal accepts flexible parameters

- Create the compose files for the lab computers (one for the watering stations, one for the field operators)

## report

- Draft the lab report

## other

- How do I get rid of the macos .DS_Store cached file with git

# release 2

## planning

- This project is my university assignment. The first release has already been finished, now it's time to do the second release. Carefully analyze the codebase and understand what has been done. Plan the rest of the work to meet all criteria. It is also very important to follow the naming convention, our teacher has written a script that checks our code based on the file names and project structure. I want to go through the implementation step by step together with you to make sure I don't miss anything. Get to know the instruction and validation rules

- This is too much work done at once, I really want to go step by step and actually learn and understand the code

- Make sure everything aligns with the documents included in the plan. I remember my professor stating the possibility to override the auth token to check if the system works correctly, check the grading file because I'm not sure

- Explain the snapshots, how to implement them

- Is everything finished? What's left to code?

## study

- What is audit? explain briefly and also tell me the polish meaning of it

- Walk me through the HTTP handler part

- So even though the token is expired I can still order waterings because it uses key, right?

## api and registry

- Is it possible and correct with the instruction to do the API in FastAPI?

- I don't like having weather related stuff inside API_Central, it feels a bit messy. Should we move it? Split it while making sure you keep all the endpoints intact.

## front

- I was wondering if it would be possible to do the frontend with Next.js

- I have been following the plan. Right now I am about to do the frontend, I want to do it in Next.js. Plan the frontend execution. Make sure it is possible to deploy it on AWS and that it is correct with the guidelines provided by the professor

- What is the proxy route for? Explain it with very simple words in Polish so it's easy for me to understand

- Do we really need the API error class? get rid of it

- Cursor shows Cannot find name 'RouteContext'

## deployment

- Continue and make sure to test the docker build locally

- The instance is a t3.small, how do I ssh in?

- The page is not loading at https://16.16.250.104/

- Wait what? Can you explain what's going on and how to fix it? (old database schema in the docker volume)

- Add the registry to the cloud compose, make the monitor interactive, create the compose file for WM_W, update .env.example and the README

- I don't know what values to put in .env, compare the current values and tell me what is left. Also why would I need to put the lab computer's IP address?

- Show me how to test everything locally, let's run it all on my Mac for now

- Let's pretend my Mac is the lab PC. Let's test everything, go with me through it all from the start with different terminals, give me all commands step by step

## security

- I think token expiry should be like 3 minutes so we can test it together with the professor during grading. is itt correct with the guideline?

- After toggling the wrong key I want you to print out both of the keys to see the difference. Print the full keys

## field operator

- The professor wants to see all field operators connected, there should be a list of them visible on the dashboard. When they disconnect and connect it should be visible

- The field operator also needs to know the updates from central, like watering finished

- Explain all changes to the field operator

- What is the expected mechanism? Is it necessary? I want something simpler and easier

## debugging

- I'm just connecting the watering stations and WS2 always shows as disconnected

## testing

- How to test?

- Done, it works now. How to test everything that has been done so far?

## other

- Generate the prompt for the next AI agent to pick up the work and follow the plan

- Fill in the prompts used in this project
