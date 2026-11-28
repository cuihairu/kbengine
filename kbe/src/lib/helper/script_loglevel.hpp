/*
This source file is part of KBEngine
For the latest info, see http://www.kbengine.org/

Copyright (c) 2008-2012 KBEngine.

KBEngine is free software: you can redistribute it and/or modify
it under the terms of the GNU Lesser General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

KBEngine is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU Lesser General Public License for more details.
 
You should have received a copy of the GNU Lesser General Public License
along with KBEngine.  If not, see <http://www.gnu.org/licenses/>.
*/
#ifndef __KBE_LOG4CXX_SCRIPTLOGLEVEL_HPP__
#define __KBE_LOG4CXX_SCRIPTLOGLEVEL_HPP__

#ifndef NO_USE_LOG4CXX
#include "log4cxx/level.h"

namespace log4cxx
{
   class ScriptLevel : public Level
   {
      DECLARE_LOG4CXX_LEVEL(ScriptLevel)

   public:
        enum
        {
            SCRIPT_INT = Level::INFO_INT + 1000,
			SCRIPT_INFO = Level::INFO_INT + 1001,
			SCRIPT_ERR = Level::INFO_INT + 1002,
			SCRIPT_DBG = Level::INFO_INT + 1003,
			SCRIPT_WAR = Level::INFO_INT + 1004,
        };

      static LevelPtr getScriptInfo();
      static LevelPtr getScriptWarning();
	  static LevelPtr getScriptError();
	  static LevelPtr getScriptDebug();
	  static LevelPtr getScript();


      ScriptLevel(int level, const LogString& name, int syslogEquivalent);

      /**
      Convert the string passed as argument to a level. If the
      conversion fails, then this method returns #DEBUG.
      */
      static LevelPtr toLevelLS(const LogString& sArg);

      /**
      Convert an integer passed as argument to a level. If the
      conversion fails, then this method returns #DEBUG.

      */
      static LevelPtr toLevel(int val);

      /**
      Convert an integer passed as argument to a level. If the
      conversion fails, then this method returns the specified default.
      */
      static LevelPtr toLevel(int val, const LevelPtr& defaultLevel);


      /**
      Convert the string passed as argument to a level. If the
      conversion fails, then this method returns the value of
      <code>defaultLevel</code>.
      */
        static LevelPtr toLevelLS(const LogString& sArg,
         const LevelPtr& defaultLevel);
   };
}

#else

namespace log4cxx
{
    // Minimal stand-in for builds without log4cxx (NO_USE_LOG4CXX=1):
    // only the LOG_TYPE_* constants are needed. Values mirror the
    // log4cxx branch (Level::INFO_INT == 20000).
    class ScriptLevel
    {
    public:
        enum
        {
            SCRIPT_INT = 21000,
            SCRIPT_INFO = 21001,
            SCRIPT_ERR = 21002,
            SCRIPT_DBG = 21003,
            SCRIPT_WAR = 21004,
        };
    };
}

#endif
#endif
